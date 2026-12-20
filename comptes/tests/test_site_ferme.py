"""Fermeture temporaire du site public (19 decembre 2026)."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings


@override_settings(MIZANE_SITE_PUBLIC_FERME=True)
class SitePublicFermeTests(TestCase):
    def test_visiteur_sans_connexion_ne_voit_aucun_contenu(self):
        reponse = self.client.get("/parcours/")
        self.assertEqual(reponse.status_code, 503)
        contenu = reponse.content.decode()
        self.assertIn("temporairement ferme", contenu)
        self.assertNotIn("3ref 7e9ek", contenu)
        self.assertNotIn("149", contenu)

    def test_accueil_ferme_pour_visiteur(self):
        reponse = self.client.get("/")
        self.assertEqual(reponse.status_code, 503)

    def test_sante_reste_ouverte(self):
        reponse = self.client.get("/sante/")
        self.assertEqual(reponse.status_code, 200)

    def test_connexion_reste_accessible(self):
        reponse = self.client.get("/comptes/se-connecter/")
        self.assertEqual(reponse.status_code, 200)

    def test_utilisateur_connecte_garde_acces(self):
        utilisateur = get_user_model().objects.create_user(
            email="test-fermeture@example.com",
            password="motdepasse-test-123",
        )
        self.client.force_login(utilisateur)
        reponse = self.client.get("/parcours/")
        self.assertNotEqual(reponse.status_code, 503)


@override_settings(MIZANE_SITE_PUBLIC_FERME=False)
class SitePublicOuvertTests(TestCase):
    def test_site_ouvert_par_defaut(self):
        reponse = self.client.get("/parcours/")
        self.assertNotEqual(reponse.status_code, 503)
