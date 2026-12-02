from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from comptes.models import Avocat, Citoyen, EvaluationAvocat


class EvaluationsTests(TestCase):
    def test_evaluation_et_pages(self):
        citoyen_user = get_user_model().objects.create_user(email="c@test.ma", password="x")
        avocat_user = get_user_model().objects.create_user(email="a@test.ma", password="x")
        Citoyen.objects.create(utilisateur=citoyen_user)
        avocat = Avocat.objects.create(utilisateur=avocat_user)
        self.client.force_login(citoyen_user)
        reponse = self.client.post(reverse("comptes:page_evaluer_avocat"), {"avocat": avocat.id, "note": "5", "rendez_vous_confirme": "oui", "commentaire": "Bien"})
        self.assertEqual(EvaluationAvocat.objects.count(), 1)
        self.assertEqual(self.client.get(reverse("comptes:page_inviter_avocat")).status_code, 200)
        self.assertEqual(self.client.get(reverse("comptes:page_suivi_pilotes")).status_code, 200)
        self.assertEqual(self.client.get(reverse("corpus:page_redacteur")).status_code, 200)
