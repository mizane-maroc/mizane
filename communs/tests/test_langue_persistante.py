from django.test import TestCase


class LanguePersistanteTests(TestCase):
    def test_langue_choisie_persiste_sur_la_page_suivante(self):
        reponse = self.client.get("/parcours/?langue=ar")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self.client.session.get("langue"), "ar")
        suivante = self.client.get("/recherche/")
        self.assertEqual(suivante.status_code, 200)
        self.assertContains(suivante, "البحث القانوني")

    def test_langue_invalide_ignoree(self):
        self.client.get("/parcours/?langue=xx")
        self.assertNotEqual(self.client.session.get("langue"), "xx")
