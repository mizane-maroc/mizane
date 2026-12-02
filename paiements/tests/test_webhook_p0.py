"""Tests du webhook de paiement P0 : idempotence, signature,
montant, garde apres refus, journal.

Les signatures sont fabriquees avec notre module
paiements.signature_webhook, secrets "test-cmi" et "test-mm"
comme dans la source B.
"""
import json

from django.test import RequestFactory, TestCase, override_settings

from paiements.models import (
    Abonnement,
    JournalWebhook,
    Paiement,
    RecuPaiement,
)
from paiements.services import initier_paiement
from paiements.services_webhook import traiter_confirmation_webhook
from paiements.signature_webhook import signer
from paiements.tests.test_services_lot5 import creer_utilisateur
from paiements.views import (
    api_webhook_cmi,
    api_webhook_mobile_money,
)

SECRET_CMI = "test-cmi"
SECRET_MM = "test-mm"
USINE = RequestFactory()


def _corps(paiement_id, reference, statut, montant):
    """Corps webhook JSON, en octets."""
    return json.dumps(
        {
            "paiement_id": paiement_id,
            "reference_paiement": reference,
            "statut": statut,
            "montant_dh": montant,
        }
    ).encode("utf-8")


def _traiter(corps, secret=SECRET_CMI, canal="cmi", signature=None):
    """Traite le corps avec une signature valable par defaut."""
    if signature is None:
        signature = signer(secret, corps)
    return traiter_confirmation_webhook(
        canal, corps, signature, secret
    )


class BaseWebhookTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )

    def _paiement(self, utilisateur=None, moyen="CMI"):
        """Paiement en attente, formule citoyen mensuel, 149 DH."""
        resultat = initier_paiement(
            utilisateur or self.citoyen, "citoyen_mensuel", moyen
        )
        self.assertEqual(resultat["statut"], "EN_ATTENTE")
        return Paiement.objects.get(id=resultat["paiement_id"])


class WebhookSuccesTests(BaseWebhookTests):
    def test_succes_confirme_abonnement_et_recu(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-1", "CONFIRME", 149)
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "PAIEMENT_CONFIRME")
        self.assertEqual(resultat.http_status, 200)
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "confirme")
        self.assertEqual(
            paiement.reference_transaction, "CMI-REF-1"
        )
        self.assertIsNotNone(paiement.confirme_le)
        self.assertEqual(paiement.abonnement.statut, "actif")
        self.assertEqual(
            Abonnement.objects.filter(
                utilisateur=self.citoyen, statut="actif"
            ).count(),
            1,
        )
        self.assertEqual(
            RecuPaiement.objects.filter(
                paiement=paiement
            ).count(),
            1,
        )
        journal = JournalWebhook.objects.get(canal="cmi")
        self.assertEqual(journal.issue, "PAIEMENT_CONFIRME")
        self.assertTrue(journal.signature_valide)
        self.assertEqual(journal.reference, "CMI-REF-1")
        self.assertEqual(
            len(journal.empreinte_corps_sha256), 64
        )

    def test_double_confirmation_deja_traite(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-2", "CONFIRME", 149)
        premier = _traiter(corps)
        self.assertEqual(premier.code, "PAIEMENT_CONFIRME")
        deuxieme = _traiter(corps)
        self.assertEqual(deuxieme.code, "DEJA_TRAITE")
        self.assertEqual(deuxieme.http_status, 200)
        self.assertEqual(
            Abonnement.objects.filter(
                utilisateur=self.citoyen, statut="actif"
            ).count(),
            1,
        )
        self.assertEqual(
            Paiement.objects.filter(
                utilisateur=self.citoyen
            ).count(),
            1,
        )
        self.assertEqual(RecuPaiement.objects.count(), 1)
        self.assertEqual(JournalWebhook.objects.count(), 2)

    def test_meme_reference_autre_paiement_deja_traite(self):
        premier_paiement = self._paiement()
        corps = _corps(
            premier_paiement.id, "CMI-REF-9", "CONFIRME", 149
        )
        self.assertEqual(_traiter(corps).code, "PAIEMENT_CONFIRME")
        autre = creer_utilisateur("autre@example.com", "citoyen")
        deuxieme_paiement = self._paiement(utilisateur=autre)
        corps = _corps(
            deuxieme_paiement.id, "CMI-REF-9", "CONFIRME", 149
        )
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "DEJA_TRAITE")
        self.assertEqual(resultat.http_status, 200)
        deuxieme_paiement.refresh_from_db()
        self.assertEqual(deuxieme_paiement.statut, "en_attente")
        self.assertEqual(
            deuxieme_paiement.abonnement.statut, "en_attente"
        )
        self.assertEqual(RecuPaiement.objects.count(), 1)

    def test_signature_prefixe_sha256_acceptee(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-3", "PAID", 149)
        signature = "sha256=" + signer(SECRET_CMI, corps)
        resultat = _traiter(corps, signature=signature)
        self.assertEqual(resultat.code, "PAIEMENT_CONFIRME")


class WebhookErreursTests(BaseWebhookTests):
    def test_reference_vide_400(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "", "CONFIRME", 149)
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "REFERENCE_MANQUANTE")
        self.assertEqual(resultat.http_status, 400)
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "en_attente")
        self.assertEqual(JournalWebhook.objects.count(), 1)
        self.assertEqual(
            JournalWebhook.objects.get().issue,
            "REFERENCE_MANQUANTE",
        )

    def test_signature_invalide_403(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-4", "CONFIRME", 149)
        resultat = _traiter(corps, signature="mauvaise")
        self.assertEqual(resultat.code, "SIGNATURE_INVALIDE")
        self.assertEqual(resultat.http_status, 403)
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "en_attente")

    def test_paiement_introuvable_404(self):
        corps = _corps(999999, "CMI-REF-5", "CONFIRME", 149)
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "PAIEMENT_INTROUVABLE")
        self.assertEqual(resultat.http_status, 404)

    def test_montant_incorrect_400(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-6", "CONFIRME", 150)
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "MONTANT_INCORRECT")
        self.assertEqual(resultat.http_status, 400)
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "en_attente")
        self.assertEqual(RecuPaiement.objects.count(), 0)

    def test_json_invalide_400(self):
        corps = b"ceci n est pas du json"
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "DEMANDE_INVALIDE")
        self.assertEqual(resultat.http_status, 400)

    def test_refus_puis_confirmation_bloquee_409(self):
        paiement = self._paiement()
        corps_refus = _corps(
            paiement.id, "CMI-REF-7", "REFUSE", 149
        )
        refus = _traiter(corps_refus)
        self.assertEqual(refus.code, "PAIEMENT_REFUSE")
        self.assertEqual(refus.http_status, 200)
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "echoue")
        corps_succes = _corps(
            paiement.id, "CMI-REF-7", "CONFIRME", 149
        )
        succes = _traiter(corps_succes)
        self.assertEqual(succes.code, "REFUS_CONFIRME_BLOQUE")
        self.assertEqual(succes.http_status, 409)
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "echoue")
        self.assertEqual(paiement.abonnement.statut, "en_attente")
        self.assertEqual(RecuPaiement.objects.count(), 0)

    def test_code_expire_200(self):
        premier = self._paiement()
        corps = _corps(premier.id, "CMI-REF-8", "EXPIRE", 149)
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "CODE_EXPIRE")
        self.assertEqual(resultat.http_status, 200)
        premier.refresh_from_db()
        self.assertEqual(premier.statut, "echoue")
        autre = creer_utilisateur("autre@example.com", "citoyen")
        deuxieme = self._paiement(utilisateur=autre)
        corps = _corps(deuxieme.id, "CMI-REF-8B", "EXPIRED", 149)
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "CODE_EXPIRE")
        deuxieme.refresh_from_db()
        self.assertEqual(deuxieme.statut, "echoue")


    def test_statut_inconnu_400_sans_marquer_echoue(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-8C", "BIDON", 149)
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "STATUT_INVALIDE")
        self.assertEqual(resultat.http_status, 400)
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "en_attente")
        self.assertEqual(
            JournalWebhook.objects.get().issue,
            "STATUT_INVALIDE",
        )
        # La confirmation valide ulterieure reste possible.
        corps = _corps(paiement.id, "CMI-REF-8C", "CONFIRME", 149)
        resultat = _traiter(corps)
        self.assertEqual(resultat.code, "PAIEMENT_CONFIRME")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "confirme")


class WebhookVuesTests(BaseWebhookTests):
    def _requete(self, vue, corps, signature):
        requete = USINE.post(
            "/",
            data=corps,
            content_type="application/json",
            HTTP_X_SIGNATURE=signature,
        )
        return vue(requete)

    @override_settings(MIZANE_CMI_SECRET="")
    def test_secret_non_configure_403(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-10", "CONFIRME", 149)
        reponse = self._requete(
            api_webhook_cmi, corps, signer(SECRET_CMI, corps)
        )
        self.assertEqual(reponse.status_code, 403)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["code"], "SECRET_NON_CONFIGURE")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "en_attente")
        journal = JournalWebhook.objects.get()
        self.assertEqual(journal.issue, "SECRET_NON_CONFIGURE")
        self.assertFalse(journal.signature_valide)

    @override_settings(MIZANE_CMI_SECRET=SECRET_CMI)
    def test_vue_cmi_succes_200(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-11", "SUCCESS", 149)
        reponse = self._requete(
            api_webhook_cmi, corps, signer(SECRET_CMI, corps)
        )
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["code"], "PAIEMENT_CONFIRME")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "confirme")

    @override_settings(MIZANE_MOBILE_MONEY_SECRET=SECRET_MM)
    def test_vue_mobile_money_succes_200(self):
        paiement = self._paiement(moyen="mobile_money")
        corps = _corps(paiement.id, "MM-REF-1", "APPROVED", 149)
        signature = signer(SECRET_MM, corps)
        reponse = self._requete(
            api_webhook_mobile_money, corps, signature
        )
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["code"], "PAIEMENT_CONFIRME")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, "confirme")
        journal = JournalWebhook.objects.get()
        self.assertEqual(journal.canal, "mobile_money")
        self.assertEqual(journal.reference, "MM-REF-1")

    @override_settings(MIZANE_CMI_SECRET=SECRET_CMI)
    def test_vue_signature_invalide_403(self):
        paiement = self._paiement()
        corps = _corps(paiement.id, "CMI-REF-12", "CONFIRME", 149)
        reponse = self._requete(
            api_webhook_cmi, corps, "mauvaise"
        )
        self.assertEqual(reponse.status_code, 403)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["code"], "SIGNATURE_INVALIDE")
