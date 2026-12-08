"""Tests Lot 6 : Passeport familial et calculateur successoral
Moudawana (critere 4.14.8)."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from comptes.models import Avocat, Citoyen
from dossiers.models import Passeport
from dossiers.services_passeport import (
    enregistrer_brouillon_passeport,
    marquer_passeport_pret,
    preparer_dossier_pour_avocat,
    transmettre_passeport_a_avocat,
)
from dossiers.services_succession import (
    ETIQUETTE_HYPOTHESE_SUCCESSION,
    calculer_succession_moudawana,
)
from journal.models import JournalHorodate

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


def creer_citoyen(email="citoyen@example.ma"):
    utilisateur = Utilisateur(email=email, role="citoyen")
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    return Citoyen.objects.create(
        utilisateur=utilisateur, nom_complet="Citoyen Test"
    )


def creer_avocat(email, palier=2):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
        justificatif_barreau_verifie=True,
    )


def _total_repartition(resultat):
    """Somme des parts totales d'une repartition."""
    return sum(
        partie["pourcentage"] for partie in resultat["repartition"]
    )


class CalculateurSuccessionTests(TestCase):
    def test_cas_reference_somme_100(self):
        """Cas de reference : epouse + pere + mere + 1 fils +
        1 fille."""
        resultat = calculer_succession_moudawana(
            epouse_survivante=True,
            pere_vivant=True,
            mere_vivante=True,
            nb_fils=1,
            nb_filles=1,
        )
        self.assertEqual(resultat["statut"], "HYPOTHESE_CALCULEE")
        self.assertEqual(
            resultat["etiquette"], ETIQUETTE_HYPOTHESE_SUCCESSION
        )
        self.assertAlmostEqual(_total_repartition(resultat), 100, delta=0.05)

    def test_epouse_seule_renvoie_avocat(self):
        """Correction B4 : sans enfants ni pere, le reliquat ne
        peut pas etre distribue : renvoi vers un avocat."""
        resultat = calculer_succession_moudawana(
            epouse_survivante=True
        )
        self.assertEqual(resultat["statut"], "NECESSITE_AVOCAT")
        self.assertEqual(
            resultat["etiquette"], ETIQUETTE_HYPOTHESE_SUCCESSION
        )

    def test_pere_mere_sans_enfants_pere_taasib(self):
        """Correction B4 : sans enfants, le pere prend le reste
        en taasib."""
        resultat = calculer_succession_moudawana(
            pere_vivant=True, mere_vivante=True
        )
        self.assertEqual(resultat["statut"], "HYPOTHESE_CALCULEE")
        self.assertAlmostEqual(_total_repartition(resultat), 100, delta=0.05)
        parts = {
            partie["heritier"]: partie["pourcentage"]
            for partie in resultat["repartition"]
        }
        self.assertAlmostEqual(parts["Mère"], 33.33, delta=0.05)
        self.assertAlmostEqual(parts["Père"], 66.67, delta=0.05)

    def test_epouse_et_fils_somme_100(self):
        resultat = calculer_succession_moudawana(
            epouse_survivante=True, nb_fils=1
        )
        self.assertEqual(resultat["statut"], "HYPOTHESE_CALCULEE")
        self.assertAlmostEqual(_total_repartition(resultat), 100, delta=0.05)
        parts = {
            partie["heritier"]: partie["pourcentage"]
            for partie in resultat["repartition"]
        }
        self.assertAlmostEqual(parts["Épouse"], 12.5, delta=0.05)
        self.assertAlmostEqual(parts["Fils (x1)"], 87.5, delta=0.05)

    def test_enfants_seuls_somme_100(self):
        resultat = calculer_succession_moudawana(nb_fils=2, nb_filles=1)
        self.assertEqual(resultat["statut"], "HYPOTHESE_CALCULEE")
        self.assertAlmostEqual(_total_repartition(resultat), 100, delta=0.05)
        parts = {
            partie["heritier"]: partie
            for partie in resultat["repartition"]
        }
        self.assertAlmostEqual(
            parts["Fils (x2)"]["pourcentage_individuel"],
            40.0,
            delta=0.05,
        )
        self.assertAlmostEqual(
            parts["Filles (x1)"]["pourcentage_individuel"],
            20.0,
            delta=0.05,
        )

    def test_fils_double_fille(self):
        resultat = calculer_succession_moudawana(nb_fils=1, nb_filles=1)
        parts = {
            partie["heritier"]: partie
            for partie in resultat["repartition"]
        }
        self.assertAlmostEqual(
            parts["Fils (x1)"]["pourcentage_individuel"],
            2 * parts["Filles (x1)"]["pourcentage_individuel"],
            delta=0.05,
        )

    def test_epouse_pere_mere_deux_filles_somme_100(self):
        """Epouse 1/8 + pere 1/6 + mere 1/6, reste aux 2 filles :
        la repartition somme a 100 %. (Le cas du 3awl, parts fixes
        superieures a 100 %, est impossible avec les 5 heritiers
        modelises : la branche reste defensive pour une extension
        future du calculateur.)"""
        resultat = calculer_succession_moudawana(
            epouse_survivante=True,
            pere_vivant=True,
            mere_vivante=True,
            nb_fils=0,
            nb_filles=2,
        )
        self.assertEqual(resultat["statut"], "HYPOTHESE_CALCULEE")
        self.assertAlmostEqual(_total_repartition(resultat), 100, delta=0.05)

    def test_cas_complexe_renvoie_avocat(self):
        resultat = calculer_succession_moudawana(
            cas_complexe_ou_incomplet=True
        )
        self.assertEqual(resultat["statut"], "NECESSITE_AVOCAT")

    def test_aucun_heritier_renvoie_avocat(self):
        resultat = calculer_succession_moudawana()
        self.assertEqual(resultat["statut"], "NECESSITE_AVOCAT")

    def test_mere_seule_renvoie_avocat(self):
        """Correction B4 : mere seule, reliquat sans preneur
        modelise : renvoi vers un avocat (le radd n'est pas
        implemente)."""
        resultat = calculer_succession_moudawana(mere_vivante=True)
        self.assertEqual(resultat["statut"], "NECESSITE_AVOCAT")

    def test_nombre_negatif_refuse(self):
        """Correction B5 : nb_fils=-1 ne leve plus DivisionByZero."""
        resultat = calculer_succession_moudawana(nb_fils=-1, nb_filles=2)
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_nombre_non_entier_refuse(self):
        resultat = calculer_succession_moudawana(nb_fils="deux")
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_cles_coherentes(self):
        """Correction B13 : chaque partie porte 'pourcentage'
        (part totale), la somme se fait sur cette cle."""
        resultat = calculer_succession_moudawana(
            epouse_survivante=True,
            pere_vivant=True,
            mere_vivante=True,
            nb_fils=1,
            nb_filles=1,
        )
        for partie in resultat["repartition"]:
            self.assertIn("heritier", partie)
            self.assertIn("pourcentage", partie)


class PasseportCycleTests(TestCase):
    def setUp(self):
        self.citoyen = creer_citoyen()
        self.avocat_p2 = creer_avocat("p2@example.ma", palier=2)
        self.avocat_p3 = creer_avocat("p3@example.ma", palier=3)
        self.avocat_p1 = creer_avocat("p1@example.ma", palier=1)

    def _brouillon_complet(self):
        return enregistrer_brouillon_passeport(
            self.citoyen,
            personne_confiance_nom="Fatima Benali",
            personne_confiance_contact="0600000099",
            inventaire_patrimoine=[
                {
                    "type": "Appartement Casablanca",
                    "titre_foncier": "12345/C",
                }
            ],
        )

    def test_brouillon_message_espace_personnel(self):
        """Correction B16 : jamais 'espace chiffre', l'inventaire
        est un JSONField en clair."""
        resultat = self._brouillon_complet()
        self.assertEqual(resultat["statut"], "brouillon")
        self.assertIn("espace personnel", resultat["message"])
        self.assertNotIn("chiffré", resultat["message"])
        self.assertNotIn("chiffre", resultat["message"])

    def test_pret_exige_personne_et_inventaire(self):
        enregistrer_brouillon_passeport(
            self.citoyen, personne_confiance_nom="Fatima"
        )
        resultat = marquer_passeport_pret(self.citoyen)
        self.assertEqual(resultat["statut"], "INCOMPLET")

    def test_cycle_brouillon_pret_transmis(self):
        self._brouillon_complet()
        pret = marquer_passeport_pret(self.citoyen)
        self.assertEqual(pret["statut"], "pret")
        transmis = transmettre_passeport_a_avocat(
            self.citoyen, self.avocat_p2, consentement_explicite=True
        )
        self.assertEqual(transmis["statut"], "transmis")
        self.assertEqual(
            transmis["avocat_destinataire"], "Avocat Test"
        )
        passeport = Passeport.objects.get(citoyen=self.citoyen)
        self.assertEqual(passeport.avocat, self.avocat_p2)
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement=JournalHorodate.EVENEMENT_TRANSMISSION_PASSEPORT,
            ).exists()
        )

    def test_transmission_avant_pret_bloquee(self):
        self._brouillon_complet()
        resultat = transmettre_passeport_a_avocat(
            self.citoyen, self.avocat_p2, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "BLOQUE")

    def test_transmission_sans_consentement_refusee(self):
        self._brouillon_complet()
        marquer_passeport_pret(self.citoyen)
        resultat = transmettre_passeport_a_avocat(
            self.citoyen, self.avocat_p2, consentement_explicite=False
        )
        self.assertEqual(resultat["statut"], "ERREUR")

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_transmission_palier_1_refusee(self):
        """Correction B1 : hors acces ouvert, la transmission
        est reservee aux paliers 2 et 3 (Avocat.palier, pas un
        role AVOCAT_*). En acces ouvert, tous les paliers
        peuvent recevoir, comme pour les dossiers F8."""
        self._brouillon_complet()
        marquer_passeport_pret(self.citoyen)
        resultat = transmettre_passeport_a_avocat(
            self.citoyen, self.avocat_p1, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "REFUSE")

    def test_transmission_palier_3_acceptee(self):
        self._brouillon_complet()
        marquer_passeport_pret(self.citoyen)
        resultat = transmettre_passeport_a_avocat(
            self.citoyen, self.avocat_p3, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "transmis")

    def test_transmis_reste_verrouille(self):
        """Corrections B8 : ni le brouillon ni le passage a PRET
        ne rouvrent un passeport transmis."""
        self._brouillon_complet()
        marquer_passeport_pret(self.citoyen)
        transmettre_passeport_a_avocat(
            self.citoyen, self.avocat_p2, consentement_explicite=True
        )
        rouvert = enregistrer_brouillon_passeport(
            self.citoyen, personne_confiance_nom="Autre"
        )
        self.assertEqual(rouvert["statut"], "VERROUILLE")
        repasse = marquer_passeport_pret(self.citoyen)
        self.assertEqual(repasse["statut"], "VERROUILLE")
        passeport = Passeport.objects.get(citoyen=self.citoyen)
        self.assertEqual(passeport.statut, Passeport.STATUT_TRANSMIS)
        self.assertEqual(passeport.avocat, self.avocat_p2)

    def test_preparer_dossier_pour_avocat(self):
        """Critere 4.14.8 : le cas complexe prepare un dossier
        dans le passeport, pret a etre transmis."""
        resultat = preparer_dossier_pour_avocat(
            self.citoyen,
            {"epouse": True, "enfants": 0, "testament": True},
        )
        self.assertEqual(resultat["statut"], "brouillon")
        passeport = Passeport.objects.get(citoyen=self.citoyen)
        self.assertEqual(
            passeport.situation_familiale["testament"], True
        )

    def test_preparer_dossier_sans_situation_refuse(self):
        resultat = preparer_dossier_pour_avocat(self.citoyen, {})
        self.assertEqual(resultat["statut"], "ERREUR")
