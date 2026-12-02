"""Tests du moteur F8 (lot 4, section 4.7 du cahier des charges).

Couvre les 8 criteres testables en code et les 4 correctifs de
l'integration : rappels au bon moment meme pour un dossier cree
il y a 2 jours, double transmission refusee, re-proposition a un
seul autre avocat apres expiration, rappels reellement livres.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from comptes.models import Avocat, Citoyen, Specialite
from dossiers.models import DossierF8
from dossiers.services_f8 import (
    accepter_dossier_f8,
    presenter_dossier_pour_avocat,
    refuser_dossier_f8,
    reproposer_dossier,
    traiter_compteurs_f8,
    transmettre_dossier_f8,
)
from journal.models import JournalHorodate, Notification

Utilisateur = get_user_model()


def creer_utilisateur(email, role):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def creer_citoyen(email="citoyen@example.com"):
    utilisateur = creer_utilisateur(email, "citoyen")
    return Citoyen.objects.create(
        utilisateur=utilisateur,
        nom_complet="Karim Benali",
        telephone="0600000001",
        ville="Casablanca",
    )


def creer_specialite(nom):
    specialite, _ = Specialite.objects.get_or_create(nom=nom)
    return specialite


def creer_avocat(email, palier=2, ville="Casablanca", specialite=None):
    utilisateur = creer_utilisateur(email, "avocat")
    avocat = Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Me Avocat Test",
        ville=ville,
        barreau="Casablanca",
        palier=palier,
    )
    if specialite is not None:
        avocat.specialites.add(specialite)
    return avocat


def creer_dossier(citoyen=None, specialite=None, ville="Casablanca"):
    citoyen = citoyen or creer_citoyen()
    return DossierF8.objects.create(
        citoyen=citoyen,
        titre="Dossier test",
        specialite=specialite,
        ville=ville,
        faits_resumes="Faits resumes du dossier.",
    )


@override_settings(MIZANE_ACCES_OUVERT=False)
class TransmettreTests(TestCase):
    def test_transmission_palier_2_ok_et_journal(self):
        citoyen = creer_citoyen()
        avocat = creer_avocat("a2@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        resultat = transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "TRANSMIS")
        dossier.refresh_from_db()
        self.assertEqual(dossier.statut, "nouveau")
        self.assertEqual(dossier.avocat, avocat)
        self.assertTrue(dossier.consentement)
        self.assertIsNotNone(dossier.consentement_date)
        self.assertEqual(dossier.avocats_sollicites, [avocat.pk])
        journal = JournalHorodate.objects.filter(
            evenement="transmission_f8", dossier=dossier
        ).first()
        self.assertIsNotNone(journal)
        self.assertEqual(journal.details["commission"], 0)
        notification = Notification.objects.filter(
            utilisateur=avocat.utilisateur,
            type_notification=Notification.TYPE_NOUVEAU_DOSSIER_F8,
        ).first()
        self.assertIsNotNone(notification)

    def test_transmission_sans_consentement_refusee(self):
        citoyen = creer_citoyen()
        avocat = creer_avocat("a2@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        resultat = transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=False
        )
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_transmission_palier_1_refusee(self):
        citoyen = creer_citoyen()
        avocat = creer_avocat("a1@example.com", palier=1)
        dossier = creer_dossier(citoyen)
        resultat = transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "REFUSE_PALIER_1")
        dossier.refresh_from_db()
        self.assertIsNone(dossier.avocat_id)

    def test_transmission_par_non_proprietaire_refusee(self):
        citoyen = creer_citoyen()
        autre = creer_citoyen("autre@example.com")
        avocat = creer_avocat("a2@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        resultat = transmettre_dossier_f8(
            dossier, avocat, autre, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        dossier.refresh_from_db()
        self.assertIsNone(dossier.avocat_id)

    def test_limite_72h_a_la_transmission_pas_a_la_creation(self):
        """Correctif 1 (partie limite) : un dossier cree il y a
        2 jours puis transmis maintenant a une limite a
        transmission + 72h, pas a creation + 72h."""
        citoyen = creer_citoyen()
        avocat = creer_avocat("a2@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        DossierF8.objects.filter(pk=dossier.pk).update(
            date_envoi=timezone.now() - timedelta(days=2)
        )
        dossier.refresh_from_db()
        self.assertIsNone(dossier.date_limite_acceptation)
        avant = timezone.now()
        transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        dossier.refresh_from_db()
        ecart = dossier.date_limite_acceptation - avant
        self.assertGreaterEqual(ecart, timedelta(hours=71, minutes=59))
        self.assertLessEqual(ecart, timedelta(hours=72, minutes=1))

    def test_double_transmission_refusee(self):
        """Correctif 2 : un dossier deja en attente chez un avocat
        ne peut pas etre retransmis a un autre."""
        citoyen = creer_citoyen()
        avocat_a = creer_avocat("aa@example.com", palier=2)
        avocat_b = creer_avocat("ab@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat_a, citoyen, consentement_explicite=True
        )
        resultat = transmettre_dossier_f8(
            dossier, avocat_b, citoyen, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        dossier.refresh_from_db()
        self.assertEqual(dossier.avocat, avocat_a)

    def test_avocat_deja_sollicite_refuse(self):
        """Correctif 2 (suite) : un avocat deja sollicite pour ce
        dossier ne l'est jamais une deuxieme fois, meme quand le
        dossier est libere et disponible."""
        citoyen = creer_citoyen()
        avocat_a = creer_avocat("aa@example.com", palier=2)
        avocat_b = creer_avocat("ab@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat_a, citoyen, consentement_explicite=True
        )
        refuser_dossier_f8(dossier, avocat_a)
        dossier.refresh_from_db()
        self.assertEqual(dossier.avocat, avocat_b)
        passe = timezone.now() - timedelta(hours=73)
        DossierF8.objects.filter(pk=dossier.pk).update(
            consentement_date=passe,
            date_limite_acceptation=passe + timedelta(hours=72),
        )
        traiter_compteurs_f8()
        dossier.refresh_from_db()
        self.assertEqual(dossier.statut, "libere")
        self.assertIsNone(dossier.avocat_id)
        resultat = transmettre_dossier_f8(
            dossier, avocat_a, citoyen, consentement_explicite=True
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        dossier.refresh_from_db()
        self.assertIsNone(dossier.avocat_id)


class MasquageEtAcceptationTests(TestCase):
    def test_identite_masquee_puis_debloquee_et_journal_143(self):
        citoyen = creer_citoyen()
        avocat = creer_avocat("a2@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        vue_avant = presenter_dossier_pour_avocat(dossier, avocat)
        self.assertIn("masquee", vue_avant["citoyen"]["nom_complet"])
        self.assertIn("Masque", vue_avant["citoyen"]["telephone"])

        resultat = accepter_dossier_f8(dossier, avocat)
        self.assertEqual(resultat["statut"], "ACCEPTE")
        self.assertEqual(
            resultat["coordonnees_citoyen"]["telephone"],
            "0600000001",
        )
        self.assertEqual(
            resultat["coordonnees_citoyen"]["nom_complet"],
            "Karim Benali",
        )
        journal = JournalHorodate.objects.filter(
            evenement="acceptation_f8", dossier=dossier
        ).first()
        self.assertIsNotNone(journal)
        self.assertEqual(journal.details["commission"], 0)
        self.assertIn("143", journal.details["base_legale"])
        self.assertTrue(
            journal.details["consentement_citoyen_verifie"]
        )

        vue_apres = presenter_dossier_pour_avocat(dossier, avocat)
        self.assertEqual(
            vue_apres["citoyen"]["nom_complet"], "Karim Benali"
        )
        self.assertEqual(
            vue_apres["citoyen"]["telephone"], "0600000001"
        )

    def test_acceptation_par_un_autre_avocat_refusee(self):
        citoyen = creer_citoyen()
        avocat_a = creer_avocat("aa@example.com", palier=2)
        avocat_b = creer_avocat("ab@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat_a, citoyen, consentement_explicite=True
        )
        resultat = accepter_dossier_f8(dossier, avocat_b)
        self.assertEqual(resultat["statut"], "ERREUR")
        dossier.refresh_from_db()
        self.assertEqual(dossier.statut, "nouveau")


class Compteur72hTests(TestCase):
    def _transmettre_il_y_a(self, heures):
        """Dossier transmis il y a `heures` heures : consentement
        et limite decales dans le passe, sans toucher a la
        creation."""
        citoyen = creer_citoyen()
        avocat = creer_avocat("a2@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        passe = timezone.now() - timedelta(hours=heures)
        DossierF8.objects.filter(pk=dossier.pk).update(
            consentement_date=passe,
            date_limite_acceptation=passe + timedelta(hours=72),
        )
        dossier.refresh_from_db()
        return dossier, avocat

    def test_aucun_rappel_pour_dossier_cree_il_y_a_2_jours(self):
        """Correctif 1 : les rappels se calculent depuis la
        transmission, pas depuis la creation. Dossier cree il y
        a 2 jours, transmis il y a 1 minute : aucun rappel."""
        citoyen = creer_citoyen()
        avocat = creer_avocat("a2@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        DossierF8.objects.filter(pk=dossier.pk).update(
            date_envoi=timezone.now() - timedelta(days=2)
        )
        dossier.refresh_from_db()
        transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        bilan = traiter_compteurs_f8()
        self.assertEqual(bilan.get("rappels_24", 0), 0)
        self.assertEqual(bilan.get("rappels_48", 0), 0)
        dossier.refresh_from_db()
        self.assertEqual(dossier.rappels_envoyes, [])

    def test_rappel_24h_livre_comme_notification(self):
        """Correctif 4 : le rappel 24h cree une vraie notification
        avant de marquer l'heure comme envoyee."""
        dossier, avocat = self._transmettre_il_y_a(heures=25)
        bilan = traiter_compteurs_f8()
        self.assertEqual(bilan.get("rappels_24", 0), 1)
        self.assertEqual(bilan.get("rappels_48", 0), 0)
        notification = Notification.objects.filter(
            utilisateur=avocat.utilisateur,
            type_notification=Notification.TYPE_DELAI,
        ).first()
        self.assertIsNotNone(notification)
        self.assertIn("48 heures", notification.contenu)
        self.assertIn("Dossier test", notification.contenu)
        dossier.refresh_from_db()
        self.assertIn(24, dossier.rappels_envoyes)
        self.assertNotIn(48, dossier.rappels_envoyes)

    def test_rappel_48h_puis_pas_de_doublon(self):
        dossier, avocat = self._transmettre_il_y_a(heures=49)
        bilan = traiter_compteurs_f8()
        self.assertEqual(bilan.get("rappels_24", 0), 1)
        self.assertEqual(bilan.get("rappels_48", 0), 1)
        self.assertEqual(
            Notification.objects.filter(
                utilisateur=avocat.utilisateur,
                type_notification=Notification.TYPE_DELAI,
            ).count(),
            2,
        )
        bilan2 = traiter_compteurs_f8()
        self.assertEqual(bilan2.get("rappels_24", 0), 0)
        self.assertEqual(bilan2.get("rappels_48", 0), 0)

    def test_expiration_libere_sans_penalite_et_repropose(self):
        """Correctif 3 (critere 4.7.5) : a l'expiration, le dossier
        est libere sans penalite puis transmis a exactement un
        seul autre avocat, jamais au precedent."""
        specialite = creer_specialite("famille")
        citoyen = creer_citoyen()
        avocat_a = creer_avocat(
            "aa@example.com",
            palier=2,
            specialite=specialite,
        )
        avocat_b = creer_avocat(
            "ab@example.com",
            palier=2,
            specialite=specialite,
        )
        dossier = creer_dossier(citoyen, specialite=specialite)
        transmettre_dossier_f8(
            dossier, avocat_a, citoyen, consentement_explicite=True
        )
        passe = timezone.now() - timedelta(hours=73)
        DossierF8.objects.filter(pk=dossier.pk).update(
            consentement_date=passe,
            date_limite_acceptation=passe + timedelta(hours=72),
        )
        dossier.refresh_from_db()
        self.assertEqual(dossier.avocat, avocat_a)
        bilan = traiter_compteurs_f8()
        self.assertEqual(bilan["liberes"], 1)
        self.assertEqual(bilan["reproposes"], 1)
        dossier.refresh_from_db()
        self.assertEqual(dossier.statut, "nouveau")
        self.assertEqual(dossier.avocat, avocat_b)
        self.assertEqual(
            dossier.avocats_sollicites, [avocat_a.pk, avocat_b.pk]
        )
        self.assertFalse(dossier.compteur_expire)
        journal = JournalHorodate.objects.filter(
            evenement="liberation_f8", dossier=dossier
        ).first()
        self.assertIsNotNone(journal)
        self.assertFalse(journal.details["penalite"])

    def test_expiration_sans_autre_avocat_reste_libere(self):
        citoyen = creer_citoyen()
        avocat_a = creer_avocat("aa@example.com", palier=2)
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat_a, citoyen, consentement_explicite=True
        )
        passe = timezone.now() - timedelta(hours=73)
        DossierF8.objects.filter(pk=dossier.pk).update(
            consentement_date=passe,
            date_limite_acceptation=passe + timedelta(hours=72),
        )
        bilan = traiter_compteurs_f8()
        self.assertEqual(bilan["liberes"], 1)
        self.assertEqual(bilan["reproposes"], 0)
        dossier.refresh_from_db()
        self.assertEqual(dossier.statut, "libere")
        self.assertIsNone(dossier.avocat_id)

    def test_refus_repropose_a_un_seul_autre_avocat(self):
        specialite = creer_specialite("famille")
        citoyen = creer_citoyen()
        avocat_a = creer_avocat(
            "aa@example.com",
            palier=2,
            specialite=specialite,
        )
        avocat_b = creer_avocat(
            "ab@example.com",
            palier=2,
            specialite=specialite,
        )
        dossier = creer_dossier(citoyen, specialite=specialite)
        transmettre_dossier_f8(
            dossier, avocat_a, citoyen, consentement_explicite=True
        )
        resultat = refuser_dossier_f8(dossier, avocat_a)
        self.assertEqual(resultat["statut"], "LIBERE")
        self.assertEqual(
            resultat["reproposition"]["statut"], "REPROPOSE"
        )
        dossier.refresh_from_db()
        self.assertEqual(dossier.statut, "nouveau")
        self.assertEqual(dossier.avocat, avocat_b)
        journal_refus = JournalHorodate.objects.filter(
            evenement="refus_f8", dossier=dossier
        ).first()
        self.assertIsNotNone(journal_refus)

    def test_reproposer_dossier_non_libere_refuse(self):
        dossier = creer_dossier()
        resultat = reproposer_dossier(dossier)
        self.assertEqual(resultat["statut"], "ERREUR")
