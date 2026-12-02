"""Tests du service E5 (carte especes 7 jours, rappel J-3, renouvellement)."""
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from comptes.models import Utilisateur
from paiements.models import Abonnement, BonPrepaye, TraceRappelJ3
from paiements.services_e5 import (
    VALIDITE_CARTE_ESPECES_JOURS,
    emettre_carte_paiement_especes_e5,
    executer_rappel_j3_avec_renouvellement_e5,
    renouveler_code_especes_e5,
    utiliser_carte_paiement_especes_e5,
)
from paiements.services_rappels import PasserelleMessage


class _PasserelleSucces(PasserelleMessage):
    def envoyer(self, destinataire, message):
        return True, ""


class PaiementEspecesE5Tests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="citoyen.e5@mizane.ma",
            password="MotDePasseValide123!",
        )
        if hasattr(self.utilisateur, "telephone"):
            self.utilisateur.telephone = "+212600000001"
            self.utilisateur.save(update_fields=["telephone"])

        self.formule = Abonnement.TYPES[0][0]
        self.abonnement = Abonnement.objects.create(
            utilisateur=self.utilisateur,
            type_abonnement=self.formule,
            montant=Decimal("99.00"),
            date_fin=timezone.localdate() + timedelta(days=3),
        )

    def test_emission_carte_partageable_validite_7_jours(self):
        carte = emettre_carte_paiement_especes_e5(
            formule_cible=self.formule,
            montant_exact=Decimal("99.00"),
        )
        self.assertTrue(carte["code_reference"].startswith("MIZ-"))
        self.assertEqual(carte["montant_exact"], "99.00")
        self.assertEqual(carte["validite_jours"], VALIDITE_CARTE_ESPECES_JOURS)
        self.assertEqual(BonPrepaye.objects.count(), 1)

    def test_code_expire_refuse_utilisation_et_reprend_par_nouveau_code(self):
        carte = emettre_carte_paiement_especes_e5(
            formule_cible=self.formule,
            montant_exact=Decimal("99.00"),
        )
        bon = BonPrepaye.objects.get(code_secret=carte["code_reference"])
        BonPrepaye.objects.filter(pk=bon.pk).update(
            cree_le=timezone.now() - timedelta(days=8)
        )

        with self.assertRaises(ValueError):
            utiliser_carte_paiement_especes_e5(
                carte["code_reference"], self.utilisateur
            )

        nouvelle_carte = renouveler_code_especes_e5(
            ancien_code_reference=carte["code_reference"],
            montant_exact=Decimal("99.00"),
        )
        self.assertTrue(nouvelle_carte["reprise_apres_expiration"])
        self.assertNotEqual(
            nouvelle_carte["code_reference"], carte["code_reference"]
        )

        bon.refresh_from_db()
        self.assertTrue(bon.est_utilise)
        self.assertIsNone(bon.utilise_par)

        with self.assertRaises(ValueError):
            utiliser_carte_paiement_especes_e5(
                carte["code_reference"], self.utilisateur
            )
        bon_valide = utiliser_carte_paiement_especes_e5(
            nouvelle_carte["code_reference"], self.utilisateur
        )
        self.assertTrue(bon_valide.est_utilise)
        self.assertEqual(bon_valide.utilise_par, self.utilisateur)

    def test_rappel_j3_avec_renouvellement_un_clic(self):
        carte = emettre_carte_paiement_especes_e5(
            formule_cible=self.formule,
            montant_exact=Decimal("99.00"),
        )
        res = executer_rappel_j3_avec_renouvellement_e5(
            abonnement=self.abonnement,
            ancien_code_reference=carte["code_reference"],
            montant_exact=Decimal("99.00"),
            message="Votre abonnement expire dans 3 jours.",
            passerelle_whatsapp=_PasserelleSucces(),
            passerelle_sms=_PasserelleSucces(),
        )
        self.assertTrue(res["rappel"]["rappel_delivre"])
        self.assertEqual(
            res["rappel"]["canal_final"], TraceRappelJ3.CANAL_WHATSAPP
        )
        self.assertNotEqual(
            res["carte_renouvellement"]["code_reference"],
            carte["code_reference"],
        )
        self.assertEqual(TraceRappelJ3.objects.count(), 1)
