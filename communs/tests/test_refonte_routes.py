"""Tests de refonte : routes GET, liens de navigation, flux
Recherche-Calculateur-Alerte F4, flux Abonnement-Checkout-Recu,
protection media et absence de tirets cadratins ou demi-cadratins
dans le HTML rendu."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from comptes.models import Avocat, Citoyen
from corpus.models import Domaine, QuestionVerifiee
from dossiers.models import AlerteDelai
from paiements.models import Paiement
from paiements.services import confirmer_paiement

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"

ROUTES_GET_PUBLIQUES = [
    "parcours:accueil",
    "recherche:page_recherche",
    "corpus:page_bibliotheque",
    "corpus:page_modeles",
    "calculateurs:index",
    "calculateurs:delais",
    "calculateurs:indemnite",
    "avocats:page_avocats",
    "parcours:abonnement",
    "mre:accueil",
    "tribunal:accueil",
    "tribunal:liste_tribunaux",
    "comptes:page_connexion",
    "comptes:page_inscription",
]


def creer_citoyen(email, mre=False):
    utilisateur = Utilisateur(email=email, role="citoyen")
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    Citoyen.objects.create(
        utilisateur=utilisateur,
        nom_complet="Citoyen Test",
        ville="Casablanca",
        pays_residence="France" if mre else "Maroc",
        est_mre=mre,
    )
    return utilisateur


def creer_avocat(email):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=2,
        justificatif_barreau_verifie=True,
    )
    return utilisateur


class RefonteRoutesTests(TestCase):
    def test_routes_get_publiques_200_ou_302(self):
        for nom in ROUTES_GET_PUBLIQUES:
            with self.subTest(route=nom):
                reponse = self.client.get(reverse(nom))
                self.assertIn(reponse.status_code, (200, 302))

    def test_liens_internes_accueil_sans_404_500(self):
        domaine = Domaine.objects.create(
            slug="test-liens",
            nom="Test liens",
            nombre_questions=1,
        )
        QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=1,
            intitule="Question de test liens",
            points={
                str(i): {"fr": f"Point {i} de test."}
                for i in range(1, 9)
            },
        )
        reponse = self.client.get(reverse("parcours:accueil"))
        texte = reponse.content.decode("utf-8")
        liens = sorted(
            set(re.findall(r'href="(/[^"#]*)"', texte))
        )
        self.assertTrue(liens)
        for lien in liens:
            if lien.startswith("/static/"):
                continue
            with self.subTest(lien=lien):
                cible = self.client.get(lien)
                self.assertNotIn(cible.status_code, (404, 500))

    def test_navigation_par_profil(self):
        profils = [
            (None, "Je suis citoyen"),
            (creer_citoyen("citoyen-nav@example.com"), "Espace citoyen"),
            (
                creer_citoyen("mre-nav@example.com", mre=True),
                "Espace MRE",
            ),
            (creer_avocat("avocat-nav@example.com"), "Espace avocat"),
        ]
        for utilisateur, attendu in profils:
            client = Client()
            if utilisateur is not None:
                client.force_login(utilisateur)
            reponse = client.get(reverse("parcours:accueil"))
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, attendu)
            texte = reponse.content.decode("utf-8")
            nav = re.search(
                r'id="navigation-principale".*?</nav>',
                texte,
                flags=re.S,
            )
            self.assertIsNotNone(nav)
            nombre_liens = nav.group(0).count("<a href=")
            self.assertLessEqual(nombre_liens, 6)

    def test_html_sans_tiret_cadratin_ni_demi_cadratin(self):
        for nom in ROUTES_GET_PUBLIQUES:
            with self.subTest(route=nom):
                reponse = self.client.get(reverse(nom))
                if reponse.status_code != 200:
                    continue
                texte = reponse.content.decode("utf-8")
                self.assertNotIn("—", texte)
                self.assertNotIn("–", texte)

    def test_media_sans_acces_direct(self):
        reponse = self.client.get("/media/pieces/test.pdf")
        self.assertEqual(reponse.status_code, 404)

    def test_nginx_media_bloque_sans_alias(self):
        chemin = (
            Path(settings.BASE_DIR) / "deploy" / "nginx-mizane.conf"
        )
        texte = chemin.read_text(encoding="utf-8")
        bloc = re.search(
            r"location\s+/media/\s*\{(?P<bloc>.*?)\}",
            texte,
            flags=re.S,
        )
        self.assertIsNotNone(bloc)
        contenu = bloc.group("bloc")
        self.assertIn("deny all;", contenu)
        self.assertIn("return 403;", contenu)
        self.assertNotIn("alias", contenu)

    def test_flux_recherche_calculateur_alerte_f4(self):
        domaine = Domaine.objects.create(
            slug="test-refonte",
            nom="Test refonte",
            nombre_questions=1,
        )
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=1,
            intitule="Question de test refonte",
            points={
                str(i): {"fr": f"Point {i} de test."}
                for i in range(1, 9)
            },
        )
        reponse = self.client.get(
            reverse("recherche:detail_question", args=[question.id])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Calculer un delai lie")
        self.assertContains(reponse, "Creer une alerte F4", count=0)

        citoyen = creer_citoyen("flux-f4@example.com")
        self.client.force_login(citoyen)
        reponse = self.client.post(
            reverse("calculateurs:delais"),
            {"date_depart": "2027-01-04", "delai": "mise_en_demeure"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Creer une alerte F4")
        reponse = self.client.post(
            reverse("alertes:nouveau"),
            {
                "libelle": "Delai flux",
                "type_delai": "mise_en_demeure",
                "date_limite": "2027-01-20",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(
            AlerteDelai.objects.filter(
                utilisateur=citoyen, libelle="Delai flux"
            ).exists()
        )

    def test_flux_abonnement_checkout_recu_pdf(self):
        citoyen = creer_citoyen("flux-paiement@example.com")
        self.client.force_login(citoyen)
        reponse = self.client.post(
            reverse("paiements:page_checkout"),
            {
                "type_abonnement": "citoyen_mensuel",
                "moyen": "CMI",
            },
        )
        paiement = Paiement.objects.get(utilisateur=citoyen)
        self.assertRedirects(
            reponse,
            reverse(
                "paiements:page_confirmation",
                args=[paiement.id],
            ),
        )
        confirmer_paiement(paiement, "CMI-REF-REFONTE-1")
        reponse = self.client.get(
            reverse(
                "paiements:page_confirmation",
                args=[paiement.id],
            )
        )
        self.assertContains(
            reponse,
            reverse(
                "paiements:recu_paiement_pdf",
                args=[paiement.id],
            ),
        )
        recu = self.client.get(
            reverse(
                "paiements:recu_paiement_pdf",
                args=[paiement.id],
            )
        )
        self.assertEqual(recu.status_code, 200)
        self.assertEqual(recu["Content-Type"], "application/pdf")
