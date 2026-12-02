"""Tests des traces de rappels J-3 et des passerelles (P1.6) :
WhatsApp d'abord, SMS en secours, notification plateforme en
plus. Une trace par tentative, un echec rejoue au passage
suivant, un succes jamais renvoye pour la meme echeance."""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase

from journal.models import Notification
from paiements.models import Abonnement, Paiement, TraceRappelJ3
from paiements.services import (
    confirmer_paiement,
    envoyer_rappels_j3_especes,
    initier_paiement,
)
from paiements.services_rappels import (
    PasserelleMessage,
    PasserelleSMS,
    PasserelleWhatsApp,
    cle_echeance_rappel_j3,
    executer_rappel_j3,
)

Utilisateur = get_user_model()

MESSAGE_RAPPEL = (
    "Votre abonnement Mizane expire dans 3 jours."
)


class PasserelleBidon(PasserelleMessage):
    """Fausse passerelle pour les tests : succes ou echec
    programme, avec la liste des appels recus."""

    def __init__(self, succes=True, erreur=""):
        self.succes = succes
        self.erreur = erreur
        self.appels = []

    def envoyer(self, destinataire, message):
        self.appels.append((destinataire, message))
        return (self.succes, self.erreur)


class TracesRappelsJ3Tests(TestCase):
    def _abonnement_especes_actif(
        self, email, jours_avant_fin, telephone="+212600000000"
    ):
        utilisateur = Utilisateur(
            email=email, role="citoyen", telephone=telephone
        )
        utilisateur.set_password("motdepasse123")
        utilisateur.save()
        resultat = initier_paiement(
            utilisateur, "citoyen_mensuel", "especes"
        )
        paiement = Paiement.objects.get(id=resultat["paiement_id"])
        confirmer_paiement(paiement, "CASHPLUS_1")
        abonnement = paiement.abonnement
        abonnement.date_fin = date.today() + timedelta(
            days=jours_avant_fin
        )
        abonnement.save()
        return abonnement

    def _traces(self, abonnement):
        return list(
            TraceRappelJ3.objects.filter(
                abonnement=abonnement
            ).order_by("id")
        )

    def test_cle_echeance_deterministe(self):
        abonnement = self._abonnement_especes_actif(
            "c1@example.com", 3
        )
        attendu = (
            f"J3-ESPECES-{abonnement.id}-"
            f"{abonnement.date_fin.isoformat()}"
        )
        self.assertEqual(
            cle_echeance_rappel_j3(abonnement), attendu
        )
        self.assertEqual(
            cle_echeance_rappel_j3(abonnement), attendu
        )

    def test_whatsapp_echec_puis_sms_succes(self):
        abonnement = self._abonnement_especes_actif(
            "c2@example.com", 3
        )
        whatsapp = PasserelleBidon(
            succes=False, erreur="WhatsApp indisponible."
        )
        sms = PasserelleBidon(succes=True)
        resultat = executer_rappel_j3(
            abonnement,
            cle_echeance_rappel_j3(abonnement),
            MESSAGE_RAPPEL,
            whatsapp,
            sms,
        )
        self.assertTrue(resultat["rappel_delivre"])
        self.assertEqual(resultat["canal_final"], "SMS")
        self.assertFalse(resultat["notification_plateforme_creee"])
        traces = self._traces(abonnement)
        self.assertEqual(len(traces), 2)
        self.assertEqual(traces[0].canal, "WHATSAPP")
        self.assertEqual(traces[0].statut, "FAILED")
        self.assertEqual(
            traces[0].erreur, "WhatsApp indisponible."
        )
        self.assertEqual(traces[1].canal, "SMS")
        self.assertEqual(traces[1].statut, "SUCCESS")
        self.assertEqual(traces[1].erreur, "")
        self.assertEqual(len(whatsapp.appels), 1)
        self.assertEqual(len(sms.appels), 1)
        self.assertEqual(
            whatsapp.appels[0][0], "+212600000000"
        )
        self.assertEqual(whatsapp.appels[0][1], MESSAGE_RAPPEL)

    def test_whatsapp_succes_pas_de_secours_sms(self):
        abonnement = self._abonnement_especes_actif(
            "c3@example.com", 3
        )
        whatsapp = PasserelleBidon(succes=True)
        sms = PasserelleBidon(succes=True)
        resultat = executer_rappel_j3(
            abonnement,
            cle_echeance_rappel_j3(abonnement),
            MESSAGE_RAPPEL,
            whatsapp,
            sms,
        )
        self.assertTrue(resultat["rappel_delivre"])
        self.assertEqual(resultat["canal_final"], "WHATSAPP")
        self.assertEqual(len(self._traces(abonnement)), 1)
        self.assertEqual(len(sms.appels), 0)

    def test_whatsapp_succes_non_renvoye_au_deuxieme_passage(self):
        abonnement = self._abonnement_especes_actif(
            "c4@example.com", 3
        )
        cle = cle_echeance_rappel_j3(abonnement)
        whatsapp = PasserelleBidon(succes=True)
        sms = PasserelleBidon(succes=True)
        executer_rappel_j3(
            abonnement, cle, MESSAGE_RAPPEL, whatsapp, sms
        )
        resultat = executer_rappel_j3(
            abonnement, cle, MESSAGE_RAPPEL, whatsapp, sms
        )
        self.assertTrue(resultat["rappel_delivre"])
        self.assertEqual(resultat["canal_final"], "WHATSAPP")
        self.assertEqual(len(whatsapp.appels), 1)
        self.assertEqual(len(self._traces(abonnement)), 1)

    def test_double_echec_sans_marquage_puis_relance(self):
        abonnement = self._abonnement_especes_actif(
            "c5@example.com", 3
        )
        cle = cle_echeance_rappel_j3(abonnement)
        whatsapp = PasserelleBidon(
            succes=False, erreur="WhatsApp indisponible."
        )
        sms = PasserelleBidon(
            succes=False, erreur="SMS indisponible."
        )
        premier = executer_rappel_j3(
            abonnement, cle, MESSAGE_RAPPEL, whatsapp, sms
        )
        self.assertFalse(premier["rappel_delivre"])
        self.assertIsNone(premier["canal_final"])
        traces = self._traces(abonnement)
        self.assertEqual(len(traces), 2)
        self.assertTrue(
            all(t.statut == "FAILED" for t in traces)
        )
        abonnement.refresh_from_db()
        self.assertFalse(abonnement.rappel_j3_especes_envoye)
        deuxieme = executer_rappel_j3(
            abonnement, cle, MESSAGE_RAPPEL, whatsapp, sms
        )
        self.assertFalse(deuxieme["rappel_delivre"])
        self.assertIsNone(deuxieme["canal_final"])
        traces = self._traces(abonnement)
        self.assertEqual(len(traces), 4)
        self.assertTrue(
            all(t.statut == "FAILED" for t in traces)
        )
        self.assertEqual(len(whatsapp.appels), 2)
        self.assertEqual(len(sms.appels), 2)
        abonnement.refresh_from_db()
        self.assertFalse(abonnement.rappel_j3_especes_envoye)

    def test_passerelles_abstraites_levent_not_implemented(self):
        abonnement = self._abonnement_especes_actif(
            "c6@example.com", 3
        )
        resultat = executer_rappel_j3(
            abonnement,
            cle_echeance_rappel_j3(abonnement),
            MESSAGE_RAPPEL,
            PasserelleWhatsApp(),
            PasserelleSMS(),
        )
        self.assertFalse(resultat["rappel_delivre"])
        self.assertIsNone(resultat["canal_final"])
        traces = self._traces(abonnement)
        self.assertEqual(len(traces), 2)
        self.assertTrue(
            all(t.statut == "FAILED" for t in traces)
        )
        self.assertIn("non branchee", traces[0].erreur)
        self.assertIn("non branchee", traces[1].erreur)

    def test_notification_plateforme_creee_et_tracee(self):
        abonnement = self._abonnement_especes_actif(
            "c7@example.com", 3
        )
        cle = cle_echeance_rappel_j3(abonnement)
        creees = []

        def creer_notification():
            creees.append(
                Notification.objects.create(
                    utilisateur=abonnement.utilisateur,
                    type_notification=Notification.TYPE_DELAI,
                    canal=Notification.CANAL_APPLICATION,
                    contenu=MESSAGE_RAPPEL,
                )
            )

        resultat = executer_rappel_j3(
            abonnement,
            cle,
            MESSAGE_RAPPEL,
            PasserelleBidon(succes=False, erreur="Pas de reseau."),
            PasserelleBidon(succes=False, erreur="Pas de reseau."),
            notif_plateforme=creer_notification,
        )
        self.assertTrue(resultat["rappel_delivre"])
        self.assertEqual(resultat["canal_final"], "PLATEFORME")
        self.assertTrue(resultat["notification_plateforme_creee"])
        self.assertEqual(len(creees), 1)
        traces = self._traces(abonnement)
        self.assertEqual(len(traces), 3)
        self.assertEqual(traces[2].canal, "PLATEFORME")
        self.assertEqual(traces[2].statut, "SUCCESS")

    def test_fonction_existante_notification_traces_sans_doublon(
        self,
    ):
        abonnement = self._abonnement_especes_actif(
            "c8@example.com", 3
        )
        self.assertEqual(envoyer_rappels_j3_especes(), 1)
        self.assertEqual(Notification.objects.count(), 1)
        abonnement.refresh_from_db()
        self.assertTrue(abonnement.rappel_j3_especes_envoye)
        traces = self._traces(abonnement)
        self.assertEqual(len(traces), 3)
        self.assertEqual(
            [t.canal for t in traces],
            ["WHATSAPP", "SMS", "PLATEFORME"],
        )
        self.assertEqual(
            [t.statut for t in traces],
            ["FAILED", "FAILED", "SUCCESS"],
        )
        self.assertEqual(
            traces[0].cle_echeance,
            cle_echeance_rappel_j3(abonnement),
        )
        self.assertEqual(envoyer_rappels_j3_especes(), 0)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(len(self._traces(abonnement)), 3)

    def test_fonction_existante_sans_telephone(self):
        abonnement = self._abonnement_especes_actif(
            "c9@example.com", 3, telephone=None
        )
        self.assertEqual(envoyer_rappels_j3_especes(), 1)
        traces = self._traces(abonnement)
        self.assertEqual(
            traces[0].erreur,
            "Aucun numero de telephone pour cet utilisateur.",
        )
        self.assertEqual(
            traces[1].erreur,
            "Aucun numero de telephone pour cet utilisateur.",
        )
        self.assertEqual(Notification.objects.count(), 1)
