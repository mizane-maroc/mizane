"""Tests des vues API veille BO (lot 5, section 4.12).

Les vues sont appelees directement (RequestFactory), comme pour
les vues F8 : l'authentification par jeton API est testee de la
meme facon.
"""
import json

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from comptes.models import JetonAPI
from corpus.models import ArticleBO, Domaine, VeilleBO
from corpus.views_veille import (
    api_preparer_veille,
    api_publier_veille,
)

Utilisateur = get_user_model()
USINE = RequestFactory()


def creer_utilisateur(email, role):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def creer_jeton(utilisateur):
    _, cle_brute = JetonAPI.emettre(utilisateur, nom="test")
    return cle_brute


def requete_post(cle, donnees):
    return USINE.post(
        "/",
        data=json.dumps(donnees),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Token {cle}",
    )


class PreparerVeilleVuesTests(TestCase):
    def setUp(self):
        self.admin = creer_utilisateur("admin@example.com", "admin")
        self.cle_admin = creer_jeton(self.admin)
        self.citoyen = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )
        self.cle_citoyen = creer_jeton(self.citoyen)
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="النص القديم",
        )

    def test_sans_jeton_401(self):
        requete = USINE.post(
            "/",
            data=json.dumps({}),
            content_type="application/json",
        )
        reponse = api_preparer_veille(requete)
        self.assertEqual(reponse.status_code, 401)

    def test_preparer_non_admin_403(self):
        requete = requete_post(
            self.cle_citoyen,
            {
                "domaine_id": self.domaine.id,
                "article_id": self.article.id,
                "loi_numero": "Loi 58-25",
                "article_numero": "30",
                "bo_numero": "BO 7510",
                "bo_date": "2026-11-20",
                "texte_arabe_nouveau": "النص الجديد",
            },
        )
        reponse = api_preparer_veille(requete)
        self.assertEqual(reponse.status_code, 403)

    def test_preparer_modifie_201(self):
        requete = requete_post(
            self.cle_admin,
            {
                "domaine_id": self.domaine.id,
                "article_id": self.article.id,
                "loi_numero": "Loi 58-25",
                "article_numero": "30",
                "bo_numero": "BO 7510",
                "bo_date": "2026-11-20",
                "texte_arabe_nouveau": "النص الجديد",
            },
        )
        reponse = api_preparer_veille(requete)
        self.assertEqual(reponse.status_code, 201)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["nature"], "MODIFIE")

    def test_preparer_date_invalide_400(self):
        requete = requete_post(
            self.cle_admin,
            {
                "domaine_id": self.domaine.id,
                "bo_numero": "BO 7510",
                "bo_date": "pas-une-date",
                "texte_arabe_nouveau": "Texte",
            },
        )
        reponse = api_preparer_veille(requete)
        self.assertEqual(reponse.status_code, 400)


class PublierVeilleVuesTests(TestCase):
    def setUp(self):
        self.admin = creer_utilisateur("admin@example.com", "admin")
        self.cle_admin = creer_jeton(self.admin)
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="النص القديم",
        )
        requete = requete_post(
            self.cle_admin,
            {
                "domaine_id": self.domaine.id,
                "article_id": self.article.id,
                "loi_numero": "Loi 58-25",
                "article_numero": "30",
                "bo_numero": "BO 7510",
                "bo_date": "2026-11-20",
                "texte_arabe_nouveau": "النص الجديد",
                "avis_avocat_recu": True,
            },
        )
        reponse = api_preparer_veille(requete)
        contenu = json.loads(reponse.content)
        self.veille = VeilleBO.objects.get(id=contenu["veille_id"])

    def test_publier_200(self):
        requete = requete_post(
            self.cle_admin,
            {
                "veille_id": self.veille.id,
                "confirmation_humaine": True,
            },
        )
        reponse = api_publier_veille(requete)
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut"], "PUBLIE")

    def test_publier_sans_confirmation_400(self):
        requete = requete_post(
            self.cle_admin,
            {
                "veille_id": self.veille.id,
                "confirmation_humaine": False,
            },
        )
        reponse = api_publier_veille(requete)
        self.assertEqual(reponse.status_code, 400)

    def test_publier_deux_fois_200_deja_publiee(self):
        requete = requete_post(
            self.cle_admin,
            {
                "veille_id": self.veille.id,
                "confirmation_humaine": True,
            },
        )
        api_publier_veille(requete)
        requete = requete_post(
            self.cle_admin,
            {
                "veille_id": self.veille.id,
                "confirmation_humaine": True,
            },
        )
        reponse = api_publier_veille(requete)
        self.assertEqual(reponse.status_code, 200)
        contenu = json.loads(reponse.content)
        self.assertEqual(contenu["statut"], "DEJA_PUBLIEE")
