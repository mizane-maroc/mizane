"""Tests Lot 6 : Bourse, Traducteur, SOS (criteres 4.14.3,
4.14.6 et 4.14.7)."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from communaute.donnees_sos import (
    AVERTISSEMENT_SOS,
    BANDEAU_NUMEROS_URGENCE,
    FICHES_SOS,
)
from communaute.models import NoteBourse
from communaute.services_bourse import (
    DISCLAIMER_BOURSE_OBLIGATOIRE,
    lister_notes_bourse_espace_prive,
    moderer_note_bourse,
    publier_note_bourse,
)
from communaute.services_traducteur import (
    MENTION_OBLIGATOIRE,
    analyser_clauses_avant_signature,
)
from comptes.models import Avocat, Citoyen
from corpus.models import ArticleBO, Domaine
from journal.models import JournalHorodate

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


def creer_utilisateur(email, role="citoyen"):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    if role == "citoyen":
        Citoyen.objects.create(
            utilisateur=utilisateur, nom_complet="Citoyen Test"
        )
    return utilisateur


def creer_avocat(email, palier=2, verifie=True):
    utilisateur = creer_utilisateur(email, role="avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Maître Test Bourse",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
        justificatif_barreau_verifie=verifie,
    )


@override_settings(MIZANE_ACCES_OUVERT=False)
class BourseTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")
        self.avocat = creer_avocat("avocat@example.ma")
        self.avocat_non_verifie = creer_avocat(
            "nonverifie@example.ma", verifie=False
        )
        self.avocat_p1 = creer_avocat("p1@example.ma", palier=1)
        self.admin = creer_utilisateur("admin@example.ma", role="admin")
        self.domaine = Domaine.objects.create(
            slug="famille", nom="Famille"
        )
        self.article = ArticleBO.objects.create(
            loi_numero="Loi 70-03",
            loi_nom="Code de la famille",
            article_numero="128",
            texte_arabe="النص الرسمي",
            bo_numero="BO 5184",
        )

    def test_citoyen_refuse_lecture_et_publication(self):
        """Critere 4.14.6 : espace prive reserve aux avocats."""
        liste = lister_notes_bourse_espace_prive(self.citoyen)
        self.assertEqual(liste["statut"], "REFUSE")
        publication = publier_note_bourse(
            self.citoyen,
            self.domaine,
            self.article,
            "TPI Casablanca",
            "Titre",
            "Contenu",
        )
        self.assertEqual(publication["statut"], "REFUSE")
        self.assertEqual(NoteBourse.objects.count(), 0)

    def test_avocat_non_verifie_refuse(self):
        """Correction B1 : la verification passe par
        Avocat.justificatif_barreau_verifie, pas par un role
        AVOCAT_* inexistant."""
        publication = publier_note_bourse(
            self.avocat_non_verifie.utilisateur,
            self.domaine,
            self.article,
            "TPI Casablanca",
            "Titre",
            "Contenu",
        )
        self.assertEqual(publication["statut"], "REFUSE")

    def test_avocat_palier_1_peut_contribuer(self):
        """La Bourse n'exige pas les paliers 2 et 3 (ils ne
        concernent que les dossiers F8 et le passeport)."""
        publication = publier_note_bourse(
            self.avocat_p1.utilisateur,
            self.domaine,
            self.article,
            "TPI Casablanca",
            "Titre P1",
            "Contenu",
        )
        self.assertEqual(publication["statut"], "PUBLIEE")

    def test_publication_disclaimer_et_journal(self):
        publication = publier_note_bourse(
            self.avocat.utilisateur,
            self.domaine,
            self.article,
            "TPI Casablanca",
            "Pratique du tribunal",
            "Note de pratique.",
        )
        self.assertEqual(publication["statut"], "PUBLIEE")
        self.assertEqual(
            publication["disclaimer"], DISCLAIMER_BOURSE_OBLIGATOIRE
        )
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement=JournalHorodate.EVENEMENT_PUBLICATION_NOTE_BOURSE,
            ).exists()
        )

    def test_lecture_disclaimer_sur_chaque_note(self):
        """Correction B11 : le disclaimer est sur chaque note
        (liste['notes'][0]) et globalement."""
        publier_note_bourse(
            self.avocat.utilisateur,
            self.domaine,
            self.article,
            "TPI Casablanca",
            "Pratique du tribunal",
            "Note de pratique.",
        )
        liste = lister_notes_bourse_espace_prive(
            self.avocat.utilisateur
        )
        self.assertEqual(liste["statut"], "OK")
        self.assertEqual(liste["total"], 1)
        self.assertEqual(
            liste["disclaimer_global"], DISCLAIMER_BOURSE_OBLIGATOIRE
        )
        note = liste["notes"][0]
        self.assertEqual(note["disclaimer"], DISCLAIMER_BOURSE_OBLIGATOIRE)

    def test_attribution_nom_complet_pas_email(self):
        """Correction B15 : Avocat.nom_complet, jamais l'email."""
        publier_note_bourse(
            self.avocat.utilisateur,
            self.domaine,
            self.article,
            "TPI Casablanca",
            "Pratique du tribunal",
            "Note de pratique.",
        )
        liste = lister_notes_bourse_espace_prive(
            self.avocat.utilisateur
        )
        attribution = liste["notes"][0][
            "auteur_visible_membres_uniquement"
        ]
        self.assertIn("Maître Test Bourse", attribution)
        self.assertIn("Barreau de Casablanca", attribution)
        self.assertNotIn("avocat@example.ma", attribution)

    def test_moderation_masque_et_trace(self):
        """Critere 4.14.6 : moderation legere tracee."""
        publier_note_bourse(
            self.avocat.utilisateur,
            self.domaine,
            self.article,
            "TPI Casablanca",
            "Pratique du tribunal",
            "Note de pratique.",
        )
        note = NoteBourse.objects.get()
        resultat = moderer_note_bourse(
            note, self.admin, masquer=True, motif="Hors sujet"
        )
        self.assertEqual(resultat["statut"], "MODERE")
        note.refresh_from_db()
        self.assertTrue(note.est_masquee_moderation)
        self.assertEqual(note.motif_moderation, "Hors sujet")
        self.assertIsNotNone(note.date_moderation)
        liste = lister_notes_bourse_espace_prive(
            self.avocat.utilisateur
        )
        self.assertEqual(liste["total"], 0)
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement=JournalHorodate.EVENEMENT_MODERATION_NOTE_BOURSE,
            ).exists()
        )

    def test_moderation_reservee_admin(self):
        publier_note_bourse(
            self.avocat.utilisateur,
            self.domaine,
            self.article,
            "TPI Casablanca",
            "Titre",
            "Contenu",
        )
        note = NoteBourse.objects.get()
        resultat = moderer_note_bourse(
            note, self.avocat.utilisateur, masquer=True
        )
        self.assertEqual(resultat["statut"], "REFUSE")


class TraducteurTests(TestCase):
    def test_texte_neutre_orange_zero_clause(self):
        """Correction B12 : le test ROUGE est dans la boucle par
        clause ; un texte neutre sort ORANGE avec zero clause."""
        resultat = analyser_clauses_avant_signature(
            "Contrat simple de prestation"
        )
        self.assertEqual(resultat["feu"], "ORANGE")
        self.assertEqual(resultat["clauses_detectees"], [])
        self.assertEqual(
            resultat["mention_obligatoire"], MENTION_OBLIGATOIRE
        )

    def test_jamais_de_feu_vert(self):
        for texte in (
            "",
            "Bonjour",
            "Contrat de bail d'habitation",
        ):
            resultat = analyser_clauses_avant_signature(texte)
            self.assertIn(resultat["feu"], ("ORANGE", "ROUGE"))
            self.assertNotEqual(resultat["feu"], "VERT")

    def test_solde_tout_compte_rouge(self):
        resultat = analyser_clauses_avant_signature(
            "Je signe ce reçu pour solde de tout compte"
        )
        self.assertEqual(resultat["feu"], "ROUGE")
        self.assertEqual(len(resultat["clauses_detectees"]), 1)
        self.assertEqual(
            resultat["clauses_detectees"][0]["clause_detectee"],
            "solde de tout compte",
        )

    def test_solidarite_accentuee_detectee(self):
        """Correction B3 : 'solidarite' detecte 'solidarité'."""
        resultat = analyser_clauses_avant_signature(
            "Les débiteurs sont tenus par une clause de solidarité."
        )
        self.assertEqual(resultat["feu"], "ORANGE")
        clauses = [
            alerte["clause_detectee"]
            for alerte in resultat["clauses_detectees"]
        ]
        self.assertIn("solidarite", clauses)

    def test_renonciation_accentuee_rouge(self):
        """Correction B3 : 'renonciation a tout recours' detecte
        'renonciation à tout recours' (clause ROUGE)."""
        resultat = analyser_clauses_avant_signature(
            "En signant, vous acceptez une renonciation à tout recours."
        )
        self.assertEqual(resultat["feu"], "ROUGE")
        clauses = [
            alerte["clause_detectee"]
            for alerte in resultat["clauses_detectees"]
        ]
        self.assertIn("renonciation a tout recours", clauses)

    def test_caution_orange(self):
        resultat = analyser_clauses_avant_signature(
            "Je me porte caution pour mon frère."
        )
        self.assertEqual(resultat["feu"], "ORANGE")
        self.assertEqual(
            resultat["clauses_detectees"][0]["clause_detectee"],
            "caution",
        )

    def test_alertes_fr_et_darija_presentes(self):
        resultat = analyser_clauses_avant_signature(
            "Clause de solidarité et caution bancaire."
        )
        self.assertEqual(len(resultat["clauses_detectees"]), 2)
        for alerte in resultat["clauses_detectees"]:
            self.assertTrue(alerte["alerte_fr"])
            self.assertTrue(alerte["alerte_darija"])

    def test_clauses_abusives_test_avocat_live(self):
        """Lot 3 (test avocat live 2026-12-08) : le texte factice
        manifestement abusif sortait ORANGE avec zero clause
        detectee. Les trois clauses doivent etre signalees."""
        texte = (
            "Penalite de 50 000 DH pour 1 jour de retard. "
            "Expulsion sans decision de justice. "
            "Depot de garantie de 6 mois jamais rembourse."
        )
        resultat = analyser_clauses_avant_signature(texte)
        self.assertEqual(resultat["feu"], "ROUGE")
        clauses = [
            alerte["clause_detectee"]
            for alerte in resultat["clauses_detectees"]
        ]
        # Le texte live dit "penalite ... pour 1 jour de retard" :
        # la formule exacte "penalite de retard" n'y est pas, c'est
        # le mot "penalite" qui la signale.
        self.assertIn("penalite", clauses)
        self.assertIn("expulsion sans decision de justice", clauses)
        self.assertIn("depot de garantie", clauses)
        self.assertIn("jamais rembourse", clauses)
        # La formule courte incluse dans la longue ne double pas
        # l'alerte : une seule alerte expulsion.
        self.assertNotIn("sans decision de justice", clauses)
        for alerte in resultat["clauses_detectees"]:
            self.assertTrue(alerte["alerte_fr"])
            self.assertTrue(alerte["alerte_darija"])
        # La formule longue exacte, quand elle est ecrite, sort
        # seule, sans doublon avec le mot court.
        resultat_long = analyser_clauses_avant_signature(
            "Penalite de retard de 2 % par jour."
        )
        clauses_long = [
            alerte["clause_detectee"]
            for alerte in resultat_long["clauses_detectees"]
        ]
        self.assertEqual(clauses_long, ["penalite de retard"])

    def test_sans_preavis_et_resiliation_immediate(self):
        resultat = analyser_clauses_avant_signature(
            "Le bailleur peut mettre fin au contrat sans preavis, "
            "resiliation immediate."
        )
        self.assertEqual(resultat["feu"], "ORANGE")
        clauses = [
            alerte["clause_detectee"]
            for alerte in resultat["clauses_detectees"]
        ]
        self.assertIn("sans preavis", clauses)
        self.assertIn("resiliation immediate", clauses)


class TraducteurVisibleTests(TestCase):
    """Lot 4 (test avocat live 2026-12-08) : l'outil existe
    (route communaute:page_traducteur_f1) mais aucun lien n'y
    menait. Il doit etre visible depuis le cockpit, la navigation
    avocat, la page d'accueil et l'index des outils."""

    def setUp(self):
        self.avocat = creer_avocat("avocat-traducteur@example.ma")

    def test_liens_vers_traducteur(self):
        from django.urls import reverse

        url_traducteur = reverse("communaute:page_traducteur_f1")
        # Index des outils (public).
        reponse = self.client.get(reverse("calculateurs:index"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, url_traducteur)
        # Page d'accueil publique (gabarit domaines.html, vitrine
        # des outils).
        reponse = self.client.get(reverse("parcours:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, url_traducteur)
        # Cockpit avocat et navigation avocat.
        self.client.force_login(self.avocat.utilisateur)
        reponse = self.client.get(
            reverse("dossiers:page_cockpit_avocat_f3")
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, url_traducteur)
        self.assertContains(reponse, "Traducteur d'actes")


class SosDonneesTests(TestCase):
    def test_cinq_fiches_trois_reflexes(self):
        """Critere 4.14.3 : 5 situations, 3 reflexes chacune."""
        self.assertEqual(len(FICHES_SOS), 5)
        for fiche in FICHES_SOS:
            self.assertEqual(len(fiche["reflexes"]), 3)
            self.assertTrue(fiche["carte_courte"])
            self.assertTrue(fiche["script_darija"])

    def test_aucun_numero_article_public(self):
        """Critere 4.14.3 : AUCUN numero d'article affiche."""
        for fiche in FICHES_SOS:
            for champ in ("carte_courte", "script_darija"):
                texte = fiche[champ].lower()
                self.assertNotIn("art.", texte)
                self.assertNotIn("article", texte)
            for reflexe in fiche["reflexes"]:
                texte = reflexe.lower()
                self.assertNotIn("art.", texte)
                self.assertNotIn("article", texte)

    def test_bandeau_numeros_urgence(self):
        numeros = {
            entree["numero"] for entree in BANDEAU_NUMEROS_URGENCE
        }
        self.assertEqual(numeros, {"15", "19", "177", "112"})

    def test_f1_premiere_heure_et_30_minutes(self):
        """Correction C1 : F1 avec 'dès la première heure' et
        '30 minutes'."""
        fiche = FICHES_SOS[0]
        self.assertEqual(fiche["code"], "SOS_1_CONTROLE_POLICE")
        reflexe_2 = fiche["reflexes"][1]
        self.assertIn("dès la première heure", reflexe_2)
        self.assertIn("30 minutes", reflexe_2)
        self.assertIn("men l'sa3a l'oula", fiche["script_darija"])

    def test_f2_delais_60_et_90_jours(self):
        """Corrections C2 et C3 : F2 avec '60 jours' et '90 jours'."""
        fiche = FICHES_SOS[1]
        self.assertIn("60 jours", fiche["reflexes"][0])
        self.assertIn("90 jours", fiche["reflexes"][2])

    def test_f3_sans_qualification_penale_fausse(self):
        """Correction C4 : F3 sans 'ki 3a9eb 3lih l'9anoun'."""
        fiche = FICHES_SOS[2]
        self.assertIn("o l'9anoun ki 7mi l'mektari", fiche["script_darija"])
        for champ in ("carte_courte", "script_darija"):
            self.assertNotIn("ki 3a9eb 3lih l'9anoun", fiche[champ])
        for reflexe in fiche["reflexes"]:
            self.assertNotIn("ki 3a9eb 3lih l'9anoun", reflexe)

    def test_f5_dixieme_jour_et_delais(self):
        """Corrections C7 et C8 : F5 avec '10e jour' et delais
        30/15 jours."""
        fiche = FICHES_SOS[4]
        self.assertIn("10e jour", fiche["reflexes"][0])
        self.assertIn("30 jours", fiche["reflexes"][1])
        self.assertIn("15 jours", fiche["reflexes"][1])

    def test_avertissement_standard_present(self):
        self.assertTrue(AVERTISSEMENT_SOS)
        self.assertIn("Mizane ma kat3awadch l'mohami", AVERTISSEMENT_SOS)
