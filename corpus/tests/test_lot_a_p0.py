"""Tests du point A1 (decouverte automatique veille BO, lot A, P0)."""

from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from communs.constantes import ROLE_ADMIN
from comptes.models import Utilisateur
from corpus.models import Domaine, VeilleBO
from journal.models import Notification


class TestWatchBoAutoA1(TestCase):
    """Verifie le comportement deterministe de watch_bo_auto sans publication auto."""

    def setUp(self):
        self.admin = Utilisateur.objects.create_user(
            email="admin.veille.a1@example.com",
            password="MotDePasseTest123!",
            role=ROLE_ADMIN,
        )

    @patch("corpus.management.commands.watch_bo_auto.proposer_brouillons_bo")
    @patch("corpus.management.commands.watch_bo_auto.extraire_articles_bo_pdf")
    @patch("corpus.management.commands.watch_bo_auto.telecharger_bo_pdf")
    @patch("corpus.management.commands.watch_bo_auto.bo_deja_connu")
    def test_cree_brouillons_detecte_sans_publier(
        self,
        mock_connu,
        mock_dl,
        mock_extract,
        mock_proposer,
    ):
        mock_connu.return_value = False
        mock_dl.return_value = {
            "statut": "TELECHARGE",
            "chemin": "/tmp/bo-9901-ar.pdf",
            "erreurs": [],
        }
        mock_extract.return_value = [
            {
                "loi_numero": "Loi 99-01",
                "article_numero": "1",
                "texte": "Texte article 1 test",
                "traduction_fr": "",
            }
        ]
        brouillon = VeilleBO.objects.create(
            bo_numero_detecte="9901",
            loi_numero="Loi 99-01",
            article_numero="1",
            nature_changement="AJOUTE",
            texte_arabe_nouveau="Texte article 1 test",
            statut="detecte",
        )
        mock_proposer.return_value = {
            "brouillons": [brouillon],
            "ajoutes": 1,
            "modifies": 0,
            "abroges": 0,
            "ignores_sans_loi": [],
        }

        call_command(
            "watch_bo_auto",
            "--numeros",
            "9901",
            "--annee",
            "2026",
            "--langue",
            "ar",
            "--date-bo",
            "2026-11-19",
        )

        brouillon.refresh_from_db()
        self.assertEqual(brouillon.statut, "detecte")
        self.assertIsNone(brouillon.date_publication)

    @patch("corpus.management.commands.watch_bo_auto.telecharger_bo_pdf")
    @patch("corpus.management.commands.watch_bo_auto.bo_deja_connu")
    def test_echec_source_notifie_administrateur(self, mock_connu, mock_dl):
        mock_connu.return_value = False
        mock_dl.return_value = {
            "statut": "ECHEC",
            "chemin": None,
            "erreurs": ["https : URLError : timeout"],
        }

        call_command(
            "watch_bo_auto",
            "--numeros",
            "9902",
            "--annee",
            "2026",
            "--langue",
            "ar",
        )

        self.assertEqual(
            VeilleBO.objects.filter(bo_numero_detecte="9902").count(), 0
        )
        notif = Notification.objects.filter(utilisateur=self.admin).first()
        self.assertIsNotNone(notif)
        self.assertEqual(notif.type_notification, Notification.TYPE_MAJ_BO)
        self.assertIn("9902", notif.contenu)

    @patch("corpus.management.commands.watch_bo_auto.proposer_brouillons_bo")
    @patch("corpus.management.commands.watch_bo_auto.extraire_articles_bo_pdf")
    @patch("corpus.management.commands.watch_bo_auto.telecharger_bo_pdf")
    @patch("corpus.management.commands.watch_bo_auto.bo_deja_connu")
    def test_extraction_vide_notifie_administrateur(
        self,
        mock_connu,
        mock_dl,
        mock_extract,
        mock_proposer,
    ):
        mock_connu.return_value = False
        mock_dl.return_value = {
            "statut": "TELECHARGE",
            "chemin": "/tmp/bo-9903-ar.pdf",
            "erreurs": [],
        }
        mock_extract.return_value = []

        call_command(
            "watch_bo_auto",
            "--numeros",
            "9903",
            "--annee",
            "2026",
            "--langue",
            "ar",
        )

        mock_proposer.assert_not_called()
        self.assertEqual(
            VeilleBO.objects.filter(bo_numero_detecte="9903").count(), 0
        )
        notif = Notification.objects.filter(utilisateur=self.admin).first()
        self.assertIsNotNone(notif)
        self.assertEqual(notif.type_notification, Notification.TYPE_MAJ_BO)
        self.assertIn("9903", notif.contenu)

    @patch("corpus.management.commands.watch_bo_auto.telecharger_bo_pdf")
    @patch("corpus.management.commands.watch_bo_auto.bo_deja_connu")
    def test_bo_deja_connu_ignore_sans_appel_reseau(self, mock_connu, mock_dl):
        mock_connu.return_value = True

        call_command(
            "watch_bo_auto",
            "--numeros",
            "9904",
            "--annee",
            "2026",
            "--langue",
            "ar",
        )

        mock_dl.assert_not_called()
        self.assertEqual(
            VeilleBO.objects.filter(bo_numero_detecte="9904").count(), 0
        )
        self.assertEqual(
            Notification.objects.filter(utilisateur=self.admin).count(), 0
        )

    @patch("corpus.management.commands.watch_bo_auto.telecharger_bo_pdf")
    @patch("corpus.management.commands.watch_bo_auto.bo_deja_connu")
    def test_domaine_introuvable_emet_alerte_admin(self, mock_connu, mock_dl):
        self.assertFalse(Domaine.objects.filter(slug="domaine-inexistant").exists())

        call_command(
            "watch_bo_auto",
            "--numeros",
            "9905",
            "--domaine",
            "domaine-inexistant",
        )

        mock_connu.assert_not_called()
        mock_dl.assert_not_called()
        notif = Notification.objects.filter(utilisateur=self.admin).first()
        self.assertIsNotNone(notif)
        self.assertEqual(notif.type_notification, Notification.TYPE_MAJ_BO)
        self.assertIn("domaine-inexistant", notif.contenu)
