"""Tests du point C4 (completion des 18 traductions darija MRE restantes, lot C, P1)."""

from django.test import TestCase

from corpus.models import Domaine, QuestionVerifiee
from mre.services_darija_c4 import (
    appliquer_traductions_darija_mre,
    decouper_passages_courts,
    verifier_ecriture_arabe_conforme,
)


class TestTraductionsDarijaMreC4(TestCase):
    """Verifie l'ecriture arabe conforme, le decoupage court, la lecture continue et zero tiret."""

    def setUp(self):
        self.domaine_mre = Domaine.objects.create(
            slug="mre",
            nom="Marocains residences a l'etranger",
        )
        for num in range(93, 111):
            QuestionVerifiee.objects.create(
                domaine=self.domaine_mre,
                numero=num,
                intitule=f"Question MRE numero {num}",
                intitule_i18n={},
                points={"1": {"fr": "Point 1"}},
            )

    def test_completion_18_questions_de_93_a_110_avec_zero_tiret(self):
        traductions = {
            num: (
                f"سؤال رقم {num} خاص بالمغاربة المقيمين بالخارج. "
                "هذا شرح مبسط بالدارجة المغربية وفق المساطر المعمول بها."
            )
            for num in range(93, 111)
        }
        qs = QuestionVerifiee.objects.filter(domaine=self.domaine_mre, numero__gte=93)
        res = appliquer_traductions_darija_mre(qs, traductions, taille_max=90)

        self.assertEqual(res["questions_mises_a_jour"], 18)
        self.assertTrue(res["lecture_continue"])

        q110 = QuestionVerifiee.objects.get(domaine=self.domaine_mre, numero=110)
        self.assertTrue(verifier_ecriture_arabe_conforme(q110.intitule_i18n["dar"]))
        self.assertGreaterEqual(len(q110.intitule_i18n["dar_passages"]), 1)
        self.assertTrue(q110.intitule_i18n["dar_lecture_continue"])

    def test_rejette_tiret_cadratin_ou_absence_arabe(self):
        with self.assertRaises(ValueError):
            decouper_passages_courts("نص فيه عارضة طويلة — ممنوعة")
        self.assertFalse(verifier_ecriture_arabe_conforme("Texte latin uniquement"))
