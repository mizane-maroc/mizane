"""Tests du point C2 (filtrage et acces rapide sur /mre/, lot C, P1)."""

from django.test import TestCase

from corpus.models import Domaine, QuestionVerifiee
from mre.services_filtrage_c2 import LIBELLE_NON_DEPOT_MRE, filtrer_questions_mre


class TestFiltrageMreC2(TestCase):
    """Verifie le filtrage par bloc/theme et la presence du libelle de non depot."""

    def setUp(self):
        self.domaine_mre = Domaine.objects.create(
            slug="mre",
            nom="Marocains residences a l'etranger",
        )
        self.q1 = QuestionVerifiee.objects.create(
            domaine=self.domaine_mre,
            numero=1,
            intitule="Achat immobilier au Maroc depuis l'etranger",
            intitule_i18n={"bloc": "bloc_1", "theme": "immobilier"},
        )
        self.q2 = QuestionVerifiee.objects.create(
            domaine=self.domaine_mre,
            numero=2,
            intitule="Procuration notariale consulaire",
            intitule_i18n={"bloc": "bloc_2", "theme": "procuration"},
        )

    def test_filtrage_par_bloc_et_theme(self):
        res_immo = filtrer_questions_mre(bloc="bloc_1", theme="immobilier")
        self.assertEqual(res_immo["total"], 1)
        self.assertEqual(res_immo["questions"][0]["numero"], 1)
        self.assertEqual(res_immo["libelle_non_depot"], LIBELLE_NON_DEPOT_MRE)

        res_proc = filtrer_questions_mre(theme="procuration")
        self.assertEqual(res_proc["total"], 1)
        self.assertEqual(res_proc["questions"][0]["numero"], 2)
