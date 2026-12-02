"""Tests du point F1 (chainage Traducteur d'actes vers Coffre, alerte F4 et Miroir F9)."""

from datetime import date, timedelta

from django.core.files.base import ContentFile
from django.test import TestCase
from django.utils import timezone

from communaute.services_chainage_f1 import (
    analyser_acte_f1,
    chainer_acte_vers_coffre_et_alerte_f4,
)
from communaute.services_traducteur import MENTION_OBLIGATOIRE
from communs.constantes import (
    ARTICLE_EN_VIGUEUR,
    PALIER_2,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
)
from comptes.models import Avocat, Citoyen, Utilisateur
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from dossiers.models import AlerteDelai, Coffre, Piece
from parcours.models import ArgumentMiroir


class TestChainageTraducteurF1(TestCase):
    """Verifie l'analyse F1, le depot dans Coffre, la creation d'AlerteDelai et le Miroir F9."""

    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.f1@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Karim Tazi",
            ville="Casablanca",
        )
        self.coffre = Coffre.objects.create(
            citoyen=self.citoyen,
            nom="Coffre F1",
        )

        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.f1@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Nadia Alaoui",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
        )

        self.domaine = Domaine.objects.create(
            slug="travail-f1",
            nom="Droit du travail",
        )
        self.article = ArticleBO.objects.create(
            loi_numero="65-99",
            loi_nom="Code du travail",
            article_numero="73",
            statut=ARTICLE_EN_VIGUEUR,
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Signature d'un recu pour solde de tout compte",
        )
        self.question.articles.add(self.article)
        self.miroir = ArgumentMiroir.objects.create(
            question=self.question,
            ordre=1,
            argument="Invoquer la signature apposée sur le document.",
            preuve_a_reunir="Conserver la copie de l'acte et les échanges écrits.",
            article=self.article,
        )

    def test_analyse_feu_rouge_mention_obligatoire_et_miroir(self):
        res = analyser_acte_f1(
            texte="Signature d'un solde de tout compte et renonciation à tout recours.",
            question=self.question,
        )
        self.assertEqual(res["feu"], "ROUGE")
        self.assertEqual(res["mention_obligatoire"], MENTION_OBLIGATOIRE)
        self.assertEqual(len(res["clauses_detectees"]), 2)
        self.assertEqual(len(res["miroir_f9"]), 1)
        self.assertEqual(res["miroir_f9"][0]["article_numero"], "73")

    def test_chainage_coffre_et_alerte_f4(self):
        maintenant = timezone.now()
        date_echeance = (maintenant + timedelta(days=3)).date()
        fichier = ContentFile(b"Contenu acte test", name="acte_f1.txt")

        res = chainer_acte_vers_coffre_et_alerte_f4(
            texte="Engagement de caution avec solidarite.",
            coffre=self.coffre,
            fichier_piece=fichier,
            nom_fichier="acte_f1.txt",
            avocat_alerte=self.avocat,
            type_delai="verification",
            date_limite_saisie=date_echeance,
            question=self.question,
            maintenant=maintenant,
        )
        self.assertEqual(res["analyse"]["feu"], "ORANGE")
        self.assertEqual(Piece.objects.filter(coffre=self.coffre).count(), 1)
        self.assertEqual(AlerteDelai.objects.filter(avocat=self.avocat).count(), 1)
        alerte = AlerteDelai.objects.get(pk=res["alerte_f4"]["alerte_id"])
        self.assertEqual(alerte.detail.type_delai, "verification")
