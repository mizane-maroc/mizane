"""Tests agenda et messagerie interne (etape 1 du rattrapage
des 47 items, conception du 9 decembre 2026).

Chaque regle de la conception a son test : sources des
echeances, tri par urgence, masquage avant acceptation, regles
de palier et d acces ouvert, rendez-vous propose/confirme/
annule, export ICS sans doublon, rappels 7 jours/48 h/24 h,
conversation seulement apres acceptation, texte seul 4 000
caracteres, marquage lu, cloture, signalement, badge, mailto
remplace.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from comptes.models import Avocat, Citoyen
from dossiers.models import (
    AlerteDelai,
    Conversation,
    DossierF8,
    Message,
    RendezVous,
    SuiviMahakimManuel,
)
from dossiers.services_agenda import (
    acces_agenda,
    annuler_rendez_vous,
    confirmer_rendez_vous,
    construire_agenda_avocat,
    envoyer_rappels_agenda,
    mes_rendez_vous_citoyen,
    proposer_rendez_vous,
)
from dossiers.services_f8 import (
    accepter_dossier_f8,
    liberer_dossier_f8,
    transmettre_dossier_f8,
)
from dossiers.services_messagerie import (
    cloturer_conversation,
    envoyer_message,
    marquer_lus,
    nombre_messages_non_lus,
    signaler_conversation,
)
from dossiers.services_palier3 import exporter_calendrier_ics_palier3
from journal.models import JournalHorodate, Notification

Utilisateur = get_user_model()
COMPTEUR = [0]


def creer_citoyen(nom="Karim Benali"):
    COMPTEUR[0] += 1
    utilisateur = Utilisateur(
        email=f"citoyen{COMPTEUR[0]}@example.com", role="citoyen"
    )
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return Citoyen.objects.create(
        utilisateur=utilisateur,
        nom_complet=nom,
        telephone="0600000001",
        ville="Casablanca",
    )


def creer_avocat(palier=2, verifie=True):
    COMPTEUR[0] += 1
    utilisateur = Utilisateur(
        email=f"avocat{COMPTEUR[0]}@example.com", role="avocat"
    )
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Me Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
        justificatif_barreau_verifie=verifie,
    )


def creer_dossier(citoyen=None, titre="Dossier test"):
    return DossierF8.objects.create(
        citoyen=citoyen or creer_citoyen(),
        titre=titre,
        ville="Casablanca",
        faits_resumes="Faits resumes du dossier.",
    )


def dossier_accepte(palier=2):
    citoyen = creer_citoyen()
    avocat = creer_avocat(palier=palier)
    dossier = creer_dossier(citoyen)
    transmettre_dossier_f8(
        dossier, avocat, citoyen, consentement_explicite=True
    )
    accepter_dossier_f8(dossier, avocat)
    dossier.refresh_from_db()
    return citoyen, avocat, dossier


class AgendaSourcesTests(TestCase):
    def test_sources_et_masquage_avant_acceptation(self):
        citoyen = creer_citoyen()
        avocat = creer_avocat()
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        agenda = construire_agenda_avocat(avocat)
        lignes = [
            ligne
            for ligne in agenda["lignes"]
            if ligne["type"] == "acceptation_f8"
        ]
        self.assertEqual(len(lignes), 1)
        self.assertNotIn("Karim", lignes[0]["detail"])
        self.assertNotIn("0600000001", str(lignes[0]))

    def test_alerte_mahakim_rdv_et_tri_urgence(self):
        citoyen, avocat, dossier = dossier_accepte()
        maintenant = timezone.now()
        AlerteDelai.objects.create(
            avocat=avocat,
            dossier=dossier,
            libelle="Delai lointain",
            date_limite=maintenant + timedelta(days=30),
        )
        AlerteDelai.objects.create(
            avocat=avocat,
            dossier=dossier,
            libelle="Delai urgent",
            date_limite=maintenant + timedelta(hours=10),
        )
        SuiviMahakimManuel.objects.create(
            dossier=dossier,
            avocat=avocat,
            statut_saisi="Audience",
            reference_mahakim="REF-1",
            date_statut=maintenant.date(),
            prochaine_date=(maintenant + timedelta(days=5)).date(),
        )
        RendezVous.objects.create(
            dossier=dossier,
            propose_par=citoyen.utilisateur,
            date_heure=maintenant + timedelta(days=3),
            mode="visio",
            statut=RendezVous.STATUT_CONFIRME,
        )
        # Un creneau seulement propose n entre pas dans l agenda.
        RendezVous.objects.create(
            dossier=dossier,
            propose_par=citoyen.utilisateur,
            date_heure=maintenant + timedelta(days=2),
            mode="cabinet",
            statut=RendezVous.STATUT_PROPOSE,
        )
        agenda = construire_agenda_avocat(avocat)
        types = [ligne["type"] for ligne in agenda["lignes"]]
        self.assertIn("mahakim", types)
        self.assertEqual(types.count("rendez_vous"), 1)
        self.assertEqual(agenda["lignes"][0]["libelle"], "Delai urgent")
        self.assertGreaterEqual(agenda["urgentes"], 1)

    @override_settings(MIZANE_ACCES_OUVERT=True)
    def test_acces_ouvert_tout_palier(self):
        self.assertTrue(acces_agenda(creer_avocat(palier=1)))

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_hors_acces_ouvert_paliers_2_3(self):
        self.assertFalse(acces_agenda(creer_avocat(palier=1)))
        self.assertTrue(acces_agenda(creer_avocat(palier=2)))
        self.assertTrue(acces_agenda(creer_avocat(palier=3)))

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_page_agenda_palier_1_explication(self):
        avocat = creer_avocat(palier=1)
        self.client.force_login(avocat.utilisateur)
        reponse = self.client.get(reverse("dossiers:page_agenda"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "paliers 2 et 3")

    def test_page_agenda_liste_et_calendrier(self):
        citoyen, avocat, dossier = dossier_accepte()
        self.client.force_login(avocat.utilisateur)
        reponse = self.client.get(reverse("dossiers:page_agenda"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Mon agenda")
        reponse = self.client.get(
            reverse("dossiers:page_agenda") + "?vue=calendrier"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Lundi")


class RendezVousTests(TestCase):
    def test_proposer_confirmer_un_seul_confirme(self):
        citoyen, avocat, dossier = dossier_accepte()
        moment = timezone.now() + timedelta(days=4)
        resultat = proposer_rendez_vous(
            dossier, citoyen.utilisateur, moment, "visio"
        )
        self.assertEqual(resultat["statut"], "PROPOSE")
        rdv = RendezVous.objects.get(pk=resultat["rendez_vous_id"])
        # Le proposant ne confirme pas son propre creneau.
        refus = confirmer_rendez_vous(rdv, citoyen.utilisateur)
        self.assertEqual(refus["statut"], "ERREUR")
        ok = confirmer_rendez_vous(rdv, avocat.utilisateur)
        self.assertEqual(ok["statut"], "CONFIRME")
        # Deuxieme creneau confirme : le premier est annule.
        resultat2 = proposer_rendez_vous(
            dossier,
            avocat.utilisateur,
            moment + timedelta(days=1),
            "cabinet",
        )
        rdv2 = RendezVous.objects.get(
            pk=resultat2["rendez_vous_id"]
        )
        confirmer_rendez_vous(rdv2, citoyen.utilisateur)
        rdv.refresh_from_db()
        self.assertEqual(rdv.statut, RendezVous.STATUT_ANNULE)
        self.assertEqual(
            RendezVous.objects.filter(
                dossier=dossier,
                statut=RendezVous.STATUT_CONFIRME,
            ).count(),
            1,
        )

    def test_annuler_et_mes_rendez_vous_citoyen(self):
        citoyen, avocat, dossier = dossier_accepte()
        autre = creer_citoyen()
        resultat = proposer_rendez_vous(
            dossier,
            avocat.utilisateur,
            timezone.now() + timedelta(days=2),
            "telephone",
        )
        rdv = RendezVous.objects.get(pk=resultat["rendez_vous_id"])
        confirmer_rendez_vous(rdv, citoyen.utilisateur)
        self.assertEqual(len(mes_rendez_vous_citoyen(citoyen)), 1)
        self.assertEqual(len(mes_rendez_vous_citoyen(autre)), 0)
        annuler_rendez_vous(rdv, citoyen.utilisateur)
        self.assertEqual(len(mes_rendez_vous_citoyen(citoyen)), 0)

    def test_tiers_ne_peut_pas_proposer(self):
        citoyen, avocat, dossier = dossier_accepte()
        tiers = creer_citoyen()
        resultat = proposer_rendez_vous(
            dossier,
            tiers.utilisateur,
            timezone.now() + timedelta(days=1),
            "visio",
        )
        self.assertEqual(resultat["statut"], "ERREUR")


class IcsEtRappelsTests(TestCase):
    @override_settings(MIZANE_ACCES_OUVERT=True)
    def test_ics_suivi_et_rdv_sans_doublon_candidate(self):
        citoyen, avocat, dossier = dossier_accepte()
        maintenant = timezone.now()
        suivi = SuiviMahakimManuel.objects.create(
            dossier=dossier,
            avocat=avocat,
            statut_saisi="Audience",
            reference_mahakim="REF-9",
            date_statut=maintenant.date(),
            prochaine_date=(maintenant + timedelta(days=6)).date(),
        )
        rdv = RendezVous.objects.create(
            dossier=dossier,
            propose_par=citoyen.utilisateur,
            date_heure=maintenant + timedelta(days=3),
            mode="visio",
            statut=RendezVous.STATUT_CONFIRME,
        )
        ics = exporter_calendrier_ics_palier3(avocat)
        self.assertIn(f"UID:mizane-suivi-{suivi.id}@mizane", ics)
        self.assertIn(f"UID:mizane-rdv-{rdv.id}@mizane", ics)
        self.assertIn("Audience / prochaine date", ics)

    def test_rappels_seuils_une_seule_fois(self):
        citoyen, avocat, dossier = dossier_accepte()
        maintenant = timezone.now()
        RendezVous.objects.create(
            dossier=dossier,
            propose_par=citoyen.utilisateur,
            date_heure=maintenant + timedelta(hours=30),
            mode="visio",
            statut=RendezVous.STATUT_CONFIRME,
        )
        crees = envoyer_rappels_agenda(avocat, maintenant)
        self.assertEqual(crees, 1)
        rappel = Notification.objects.filter(
            utilisateur=avocat.utilisateur,
            type_notification=Notification.TYPE_DELAI,
        ).last()
        self.assertIn("(48 h)", rappel.contenu)
        self.assertEqual(
            rappel.canal, Notification.CANAL_APPLICATION
        )
        # Deuxieme passage : aucun doublon.
        self.assertEqual(
            envoyer_rappels_agenda(avocat, maintenant), 0
        )

    def test_rappel_alerte_7_jours(self):
        citoyen, avocat, dossier = dossier_accepte()
        maintenant = timezone.now()
        AlerteDelai.objects.create(
            avocat=avocat,
            dossier=dossier,
            libelle="Delai dans 6 jours",
            date_limite=maintenant + timedelta(days=6),
        )
        envoyer_rappels_agenda(avocat, maintenant)
        self.assertTrue(
            Notification.objects.filter(
                utilisateur=avocat.utilisateur,
                type_notification=Notification.TYPE_DELAI,
                contenu__contains="(168 h)",
            ).exists()
        )


class MessagerieTests(TestCase):
    def test_pas_de_conversation_avant_acceptation(self):
        citoyen = creer_citoyen()
        avocat = creer_avocat()
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        self.assertFalse(
            Conversation.objects.filter(dossier=dossier).exists()
        )

    def test_creation_automatique_a_acceptation(self):
        citoyen, avocat, dossier = dossier_accepte()
        conversation = Conversation.objects.get(dossier=dossier)
        self.assertEqual(conversation.citoyen, citoyen)
        self.assertEqual(conversation.avocat, avocat)
        self.assertFalse(conversation.cloturee)
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement="conversation_creee", dossier=dossier
            ).exists()
        )

    def test_envoi_notification_sans_texte_et_badge(self):
        citoyen, avocat, dossier = dossier_accepte()
        conversation = Conversation.objects.get(dossier=dossier)
        resultat = envoyer_message(
            conversation, citoyen.utilisateur, "Bonjour maitre"
        )
        self.assertEqual(resultat["statut"], "ENVOYE")
        notification = Notification.objects.filter(
            utilisateur=avocat.utilisateur,
            type_notification=Notification.TYPE_MESSAGE,
        ).last()
        self.assertIsNotNone(notification)
        self.assertNotIn("Bonjour maitre", notification.contenu)
        self.assertEqual(
            nombre_messages_non_lus(avocat.utilisateur), 1
        )
        marques = marquer_lus(conversation, avocat.utilisateur)
        self.assertEqual(marques, 1)
        self.assertEqual(
            nombre_messages_non_lus(avocat.utilisateur), 0
        )
        message = Message.objects.get(conversation=conversation)
        self.assertTrue(message.lu)
        self.assertIsNotNone(message.lu_le)

    def test_texte_trop_long_et_tiers_refuses(self):
        citoyen, avocat, dossier = dossier_accepte()
        conversation = Conversation.objects.get(dossier=dossier)
        long = envoyer_message(
            conversation, citoyen.utilisateur, "x" * 4001
        )
        self.assertEqual(long["statut"], "ERREUR")
        tiers = creer_citoyen()
        refuse = envoyer_message(
            conversation, tiers.utilisateur, "Bonjour"
        )
        self.assertEqual(refuse["statut"], "ERREUR")
        self.assertEqual(
            Message.objects.filter(conversation=conversation).count(),
            0,
        )

    def test_cloture_bloque_envoi(self):
        citoyen, avocat, dossier = dossier_accepte()
        conversation = Conversation.objects.get(dossier=dossier)
        cloturer_conversation(
            conversation,
            Conversation.MOTIF_DOSSIER_CLOS,
            acteur=avocat.utilisateur,
        )
        resultat = envoyer_message(
            conversation, citoyen.utilisateur, "Encore un mot"
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement="conversation_cloturee", dossier=dossier
            ).exists()
        )

    def test_signalement_sans_contenu(self):
        citoyen, avocat, dossier = dossier_accepte()
        conversation = Conversation.objects.get(dossier=dossier)
        envoyer_message(
            conversation, avocat.utilisateur, "Texte secret"
        )
        resultat = signaler_conversation(
            conversation, citoyen.utilisateur
        )
        self.assertEqual(resultat["statut"], "SIGNALE")
        journal = JournalHorodate.objects.filter(
            evenement="conversation_signalee", dossier=dossier
        ).last()
        self.assertNotIn("Texte secret", str(journal.details))

    def test_liberation_cloture_conversation(self):
        citoyen, avocat, dossier = dossier_accepte()
        liberer_dossier_f8(dossier, motif="REFUS_AVOCAT")
        conversation = Conversation.objects.get(dossier=dossier)
        self.assertTrue(conversation.cloturee)
        self.assertEqual(
            conversation.motif_cloture,
            Conversation.MOTIF_DOSSIER_LIBERE,
        )

    def test_pages_conversations_et_fil(self):
        citoyen, avocat, dossier = dossier_accepte()
        conversation = Conversation.objects.get(dossier=dossier)
        envoyer_message(
            conversation, citoyen.utilisateur, "Premier message"
        )
        self.client.force_login(avocat.utilisateur)
        reponse = self.client.get(
            reverse("dossiers:page_conversations")
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Mes conversations")
        reponse = self.client.get(
            reverse(
                "dossiers:page_conversation",
                kwargs={"dossier_id": dossier.id},
            )
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Premier message")
        # Ouvrir le fil marque lu.
        self.assertEqual(
            nombre_messages_non_lus(avocat.utilisateur), 0
        )

    def test_fil_refuse_avant_acceptation(self):
        citoyen = creer_citoyen()
        avocat = creer_avocat()
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        self.client.force_login(avocat.utilisateur)
        reponse = self.client.get(
            reverse(
                "dossiers:page_conversation",
                kwargs={"dossier_id": dossier.id},
            )
        )
        self.assertEqual(reponse.status_code, 403)

    def test_mailto_remplace_sur_page_dossier(self):
        citoyen, avocat, dossier = dossier_accepte()
        # Le lecteur detail est la page reception MRE : on force
        # le dossier en MRE pour l ouvrir.
        citoyen.est_mre = True
        citoyen.save()
        self.client.force_login(avocat.utilisateur)
        reponse = self.client.get(
            reverse(
                "dossiers:page_reception_mre_detail",
                kwargs={"dossier_id": dossier.id},
            )
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "mailto:")
        self.assertContains(reponse, "Écrire au citoyen")


class CorrectionsRevueTests(TestCase):
    def test_confirmation_refusee_avant_acceptation(self):
        citoyen = creer_citoyen()
        avocat = creer_avocat()
        dossier = creer_dossier(citoyen)
        transmettre_dossier_f8(
            dossier, avocat, citoyen, consentement_explicite=True
        )
        resultat = proposer_rendez_vous(
            dossier,
            citoyen.utilisateur,
            timezone.now() + timedelta(days=3),
            "visio",
        )
        self.assertEqual(resultat["statut"], "PROPOSE")
        rdv = RendezVous.objects.get(pk=resultat["rendez_vous_id"])
        refus = confirmer_rendez_vous(rdv, avocat.utilisateur)
        self.assertEqual(refus["statut"], "ERREUR")
        agenda = construire_agenda_avocat(avocat)
        self.assertNotIn(
            "Karim Benali", str(agenda["lignes"])
        )

    def test_rendez_vous_passe_refuse(self):
        citoyen, avocat, dossier = dossier_accepte()
        resultat = proposer_rendez_vous(
            dossier,
            citoyen.utilisateur,
            timezone.now() - timedelta(days=1),
            "visio",
        )
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_retour_externe_refuse(self):
        citoyen, avocat, dossier = dossier_accepte()
        resultat = proposer_rendez_vous(
            dossier,
            avocat.utilisateur,
            timezone.now() + timedelta(days=2),
            "visio",
        )
        rdv = RendezVous.objects.get(pk=resultat["rendez_vous_id"])
        self.client.force_login(citoyen.utilisateur)
        reponse = self.client.post(
            reverse(
                "dossiers:confirmer_rendez_vous",
                kwargs={"rendez_vous_id": rdv.id},
            ),
            {"retour": "//exemple-externe.test/"},
        )
        self.assertNotIn(
            "exemple-externe", reponse.headers.get("Location", "")
        )
