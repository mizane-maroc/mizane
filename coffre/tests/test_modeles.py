"""Tests du modele DepotCoffre (Lot 2)."""
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from coffre.models import DepotCoffre
from comptes.models import Citoyen
from corpus.models import Domaine
from dossiers.models import Coffre, Piece

Utilisateur = get_user_model()

MEDIA_TEST = tempfile.mkdtemp()
STOCKAGE_TEST = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": MEDIA_TEST},
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}


def creer_citoyen(email="citoyen@example.com"):
    utilisateur = Utilisateur(email=email, role="citoyen")
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return Citoyen.objects.create(
        utilisateur=utilisateur, nom_complet="Citoyen Test"
    )


@override_settings(STORAGES=STOCKAGE_TEST)
class DepotCoffreModeleTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_TEST, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.citoyen = creer_citoyen()
        self.coffre = Coffre.objects.create(citoyen=self.citoyen)
        self.domaine = Domaine.objects.create(
            slug="travail", nom="Travail"
        )

    def _creer_piece(self, nom="contrat.pdf"):
        piece = Piece(
            coffre=self.coffre,
            nom_fichier=nom,
            source=Piece.SOURCE_COFFRE,
        )
        piece.fichier.save(
            nom, SimpleUploadedFile(nom, b"contenu test"), save=False
        )
        piece.save()
        return piece

    def test_depot_lie_piece_et_domaine(self):
        piece = self._creer_piece()
        depot = DepotCoffre.objects.create(
            piece=piece, domaine=self.domaine
        )
        self.assertEqual(depot.piece, piece)
        self.assertEqual(depot.domaine.nom, "Travail")
        self.assertIn("contrat.pdf", str(depot))

    def test_une_piece_un_seul_depot(self):
        piece = self._creer_piece()
        DepotCoffre.objects.create(piece=piece, domaine=self.domaine)
        with self.assertRaises(Exception):
            DepotCoffre.objects.create(piece=piece, domaine=self.domaine)

    def test_piece_porte_date_depot(self):
        piece = self._creer_piece()
        self.assertIsNotNone(piece.date_depot)
