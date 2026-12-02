from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class EspecesMessageTests(TestCase):
    def test_message_especes_complet(self):
        user = get_user_model().objects.create_user(email="cash@test.ma", password="x")
        self.client.force_login(user)
        reponse = self.client.post(reverse("parcours:abonnement"), {"type_abonnement": "citoyen_mensuel", "moyen": "especes"})
        self.assertContains(reponse, "MZN-")
        self.assertContains(reponse, "Cash Plus")
        self.assertContains(reponse, "Code valable")
