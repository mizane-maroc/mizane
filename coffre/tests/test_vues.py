"""Tests des vues du coffre-fort (Lot 2, criteres 4.6-1 a 4.6-4)."""
import html
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from coffre.constantes import TAILLE_MAX_LIBELLE
from coffre.models import DepotCoffre
from comptes.models import Citoyen
from corpus.models import Domaine
from dossiers.models import Coffre, Piece

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"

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

AVERTISSEMENT = "ne remplace pas la consultation d'un avocat"


def _contenu(reponse):
    """Contenu HTML de la reponse, avec les entites decodees."""
    return html.unescape(reponse.content.decode("utf-8"))


def creer_utilisateur(email, mot_de_passe=MOT_DE_PASSE):
    utilisateur = Utilisateur(email=email, role="citoyen")
    utilisateur.set_password(mot_de_passe)
    utilisateur.save()
    Citoyen.objects.create(
        utilisateur=utilisateur, nom_complet="Citoyen Test"
    )
    return utilisateur


def creer_domaine(slug, nom):
    return Domaine.objects.create(slug=slug, nom=nom)


@override_settings(STORAGES=STOCKAGE_TEST)
class CoffreVuesTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_TEST, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.utilisateur = creer_utilisateur("citoyen@exemple.ma")
        self.client.force_login(self.utilisateur)
        self.domaine_travail = creer_domaine("travail", "Travail")
        self.domaine_famille = creer_domaine("famille", "Famille")
        self.domaine_immobilier = creer_domaine(
            "immobilier", "Immobilier"
        )

    def _deposer(self, nom, domaine, contenu=b"contenu test"):
        return self.client.post(
            reverse("coffre:deposer"),
            {
                "fichier": SimpleUploadedFile(nom, contenu),
                "domaine": domaine.id,
                "nature": "Contrat",
            },
        )

    def test_anonyme_redirige_vers_connexion(self):
        self.client.logout()
        reponse = self.client.get(reverse("coffre:accueil"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/se-connecter/", reponse.url)

    def test_accueil_affiche_limites_avant_depot(self):
        """Limite de taille et formats affiches avant le depot."""
        reponse = self.client.get(reverse("coffre:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, TAILLE_MAX_LIBELLE)
        self.assertContains(reponse, "PDF")
        self.assertContains(reponse, "JPG")
        self.assertIn(AVERTISSEMENT, _contenu(reponse))

    def test_accueil_libelles_honnetes(self):
        """Organisation et date de depot seulement, sans les deux
        mentions exclues par le critere 4.6-2."""
        reponse = self.client.get(reverse("coffre:accueil"))
        contenu = reponse.content.decode("utf-8")
        self.assertIn("organiser tes pieces", contenu)
        self.assertIn("date de depot", contenu)
        for mention in _mentions_exclues():
            self.assertNotIn(mention, contenu)

    def test_fichiers_coffre_sans_mentions_exclues(self):
        """Grep sur les gabarits et le code du coffre : 0 mention
        exclue par le critere 4.6-2."""
        racine = Path(__file__).resolve().parent.parent
        fichiers = (
            list(racine.glob("templates/**/*.html"))
            + list(racine.glob("*.py"))
        )
        for chemin in fichiers:
            texte = chemin.read_text(encoding="utf-8")
            for mention in _mentions_exclues():
                self.assertNotIn(
                    mention,
                    texte,
                    f"Mention exclue trouvee dans {chemin}",
                )

    def test_depot_reussi_cree_piece_et_depot(self):
        """Depot sans F8 : 0 envoi reseau vers un tiers (critere
        4.6-4 : aucun courriel, aucune transmission)."""
        reponse = self._deposer("contrat.pdf", self.domaine_travail)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(Piece.objects.count(), 1)
        piece = Piece.objects.get()
        self.assertEqual(piece.source, Piece.SOURCE_COFFRE)
        self.assertEqual(piece.nom_fichier, "contrat.pdf")
        self.assertIsNotNone(piece.date_depot)
        self.assertEqual(piece.format_fichier, "pdf")
        depot = DepotCoffre.objects.get(piece=piece)
        self.assertEqual(depot.domaine, self.domaine_travail)
        self.assertEqual(len(mail.outbox), 0)

    def test_depot_stocke_en_repertoire_prive_par_utilisateur(self):
        self._deposer("contrat.pdf", self.domaine_travail)
        piece = Piece.objects.get()
        prefixe = (
            f"pieces/coffre-prive/{self.utilisateur.id}/"
        )
        self.assertTrue(piece.fichier.name.startswith(prefixe))

    def test_trois_depots_trois_dates_trois_domaines_visibles(self):
        """Critere 4.6-1 : 3 depots, 3 dates et 3 domaines visibles."""
        citoyen = self.utilisateur.profil_citoyen
        coffre = Coffre.objects.create(citoyen=citoyen)
        dates = []
        for numero, domaine in enumerate(
            [
                self.domaine_travail,
                self.domaine_famille,
                self.domaine_immobilier,
            ]
        ):
            nom = f"piece{numero}.pdf"
            piece = Piece(
                coffre=coffre,
                nom_fichier=nom,
                source=Piece.SOURCE_COFFRE,
            )
            piece.fichier.save(
                nom,
                SimpleUploadedFile(nom, b"contenu test"),
                save=False,
            )
            piece.save()
            DepotCoffre.objects.create(piece=piece, domaine=domaine)
            date_depot = timezone.now() - timedelta(days=numero)
            Piece.objects.filter(pk=piece.pk).update(
                date_depot=date_depot
            )
            dates.append(date_depot)
        reponse = self.client.get(reverse("coffre:accueil"))
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        for domaine in ["Travail", "Famille", "Immobilier"]:
            self.assertIn(domaine, contenu)
        for date_depot in dates:
            self.assertIn(
                date_depot.strftime("%d/%m/%Y"), contenu
            )
        for numero in range(3):
            self.assertIn(f"piece{numero}.pdf", contenu)

    def test_depot_format_refuse(self):
        reponse = self._deposer("script.exe", self.domaine_travail)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Format non accepte")
        self.assertEqual(Piece.objects.count(), 0)

    def test_depot_trop_lourd_refuse(self):
        contenu = b"x" * (10 * 1024 * 1024 + 1)
        reponse = self._deposer(
            "gros.pdf", self.domaine_travail, contenu=contenu
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "trop lourd")
        self.assertEqual(Piece.objects.count(), 0)

    def test_telechargement_proprietaire_seulement(self):
        self._deposer("contrat.pdf", self.domaine_travail)
        piece = Piece.objects.get()
        url = reverse("coffre:telecharger", args=[piece.id])
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(b"".join(reponse.streaming_content), b"contenu test")
        autre = creer_utilisateur("autre@exemple.ma")
        self.client.force_login(autre)
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 404)
        self.client.logout()
        reponse = self.client.get(url)
        self.assertEqual(reponse.status_code, 302)

    def test_suppression_proprietaire_seulement(self):
        self._deposer("contrat.pdf", self.domaine_travail)
        piece = Piece.objects.get()
        url = reverse("coffre:supprimer", args=[piece.id])
        autre = creer_utilisateur("autre@exemple.ma")
        self.client.force_login(autre)
        reponse = self.client.post(url)
        self.assertEqual(reponse.status_code, 404)
        self.assertEqual(Piece.objects.count(), 1)
        self.client.force_login(self.utilisateur)
        reponse = self.client.post(url)
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(Piece.objects.count(), 0)
        self.assertEqual(DepotCoffre.objects.count(), 0)


def _mentions_exclues():
    """Les deux mentions exclues par le critere 4.6-2, avec et sans
    accents, construites par morceaux pour que ce fichier de test
    ne les contienne pas en clair."""
    return [
        "preuve " + "légale",
        "preuve " + "legale",
        "horodatage " + "certifié",
        "horodatage " + "certifie",
    ]
