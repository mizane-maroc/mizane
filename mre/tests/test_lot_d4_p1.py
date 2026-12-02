"""Tests du point D4 (priorisation des liaisons ArticleBO manquantes blocs D, E, F et B, lot D, P1)."""

from django.test import TestCase

from communs.constantes import ARTICLE_EN_VIGUEUR, ROLE_ADMIN, ROLE_AVOCAT
from comptes.models import Utilisateur
from corpus.models import ArticleBO, Domaine, QuestionVerifiee, VeilleBO
from mre.services_liaisons_bo_d4 import (
    NOMBRE_CIBLE_LIAISONS_MANQUANTES_D4,
    enregistrer_proposition_liaison_bo_d4,
    lister_liaisons_bo_manquantes_priorisees,
)


class TestPriorisationLiaisonsBoD4(TestCase):
    """Verifie la priorisation D/E/F/B, la trace sans publication auto et l'avis avocat."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="mre-d4",
            nom="MRE D4",
        )
        self.admin = Utilisateur.objects.create_user(
            email="admin.d4@example.com",
            password="MotDePasseTest123!",
            role=ROLE_ADMIN,
        )
        self.avocat = Utilisateur.objects.create_user(
            email="avocat.d4@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.article = ArticleBO.objects.create(
            loi_numero="Loi 70-03",
            loi_nom="Code de la famille",
            article_numero="49",
            bo_numero="5184",
            statut=ARTICLE_EN_VIGUEUR,
        )

        self.q_b = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question bloc B sans BO",
            intitule_i18n={"bloc": "B"},
        )
        self.q_d = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=2,
            intitule="Question bloc D sans BO",
            intitule_i18n={"bloc": "D"},
        )
        self.q_e = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=3,
            intitule="Question bloc E sans BO",
            intitule_i18n={"bloc": "E"},
        )
        self.q_f = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=4,
            intitule="Question bloc F sans BO",
            intitule_i18n={"bloc": "F"},
        )

    def test_priorisation_ordre_d_e_f_b_et_reference_63(self):
        res = lister_liaisons_bo_manquantes_priorisees(domaine_slug="mre-d4")
        self.assertEqual(
            res["reference_liaisons_manquantes"],
            NOMBRE_CIBLE_LIAISONS_MANQUANTES_D4,
        )
        self.assertFalse(res["publication_automatique"])
        self.assertTrue(res["validation_humaine_obligatoire"])
        self.assertTrue(res["avis_avocat_obligatoire"])

        blocs_ordonnes = [item["bloc"] for item in res["questions"]]
        self.assertEqual(blocs_ordonnes, ["D", "E", "F", "B"])

    def test_proposition_sans_avis_avocat_reste_brouillon_et_ne_publie_pas(self):
        res = enregistrer_proposition_liaison_bo_d4(
            question=self.q_d,
            article_bo=self.article,
            verificateur=self.admin,
            avis_avocat_recu=False,
            confirmation_humaine=False,
        )
        self.assertEqual(res["statut_veille"], "brouillon")
        self.assertFalse(res["publication_automatique"])
        self.assertFalse(res["article_lie_directement"])
        self.assertEqual(self.q_d.articles.count(), 0)

        veille = VeilleBO.objects.get(pk=res["veille_id"])
        self.assertNotEqual(veille.statut, "publie")
