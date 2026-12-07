"""Tests du parcours guide F3 (Lot 2, agent PARCOURS).

Critere 4.3-1 : le parcours affiche les etapes dans l'ordre, avec
check-list de pieces a cocher ; test : parcours complet, toutes
les etapes cochables.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from parcours.models import Parcours
from parcours.tests.utilitaires import creer_question

Utilisateur = get_user_model()
AVERTISSEMENT = settings.MIZANE_AVERTISSEMENT["fr"]


def _creer_utilisateur(email):
    utilisateur = Utilisateur.objects.create(email=email)
    utilisateur.set_password("motdepasse-test-123")
    utilisateur.save()
    return utilisateur


class ParcoursVuesTestCase(TestCase):
    """Navigation du parcours et cochage des etapes."""

    def setUp(self):
        self.question = creer_question(
            "1. Etape un de test. 2. Etape deux de test. "
            "3. Etape trois de test.",
            "Piece un de test ; piece deux de test.",
        )
        self.utilisateur = _creer_utilisateur("citoyen@test.ma")

    def test_accueil_liste_domaines(self):
        reponse = self.client.get(reverse("parcours:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Voir tous les domaines")
        self.assertContains(reponse, AVERTISSEMENT)
        reponse_domaines = self.client.get(reverse("parcours:page_domaines"))
        self.assertEqual(reponse_domaines.status_code, 200)
        self.assertContains(reponse_domaines, "Domaine de test")

    def test_accueil_connecte_citoyen_montre_premieres_etapes(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(reverse("parcours:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Mon espace Mizane")
        self.assertContains(reponse, "Décrire le problème")
        self.assertContains(reponse, "Lire la réponse en 8 points")
        self.assertContains(reponse, "Constituer le dossier")
        self.assertContains(reponse, "Envoyer le dossier à un avocat")
        self.assertNotContains(reponse, "Connais ton droit avant")

    def test_accueil_connecte_avocat_montre_etapes_avocat(self):
        avocat = _creer_utilisateur("avocat@test.ma")
        avocat.role = "avocat"
        avocat.save()
        self.client.force_login(avocat)
        reponse = self.client.get(reverse("parcours:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Mon espace Mizane")
        self.assertContains(reponse, "Compléter la fiche et le palier")
        self.assertContains(reponse, "Recevoir les dossiers citoyens")
        self.assertContains(reponse, "Accepter et répondre dans le cockpit")
        self.assertNotContains(reponse, "Décrire le problème")

    def test_accueil_anonyme_montre_accueil_public(self):
        reponse = self.client.get(reverse("parcours:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Connais ton droit avant")
        self.assertNotContains(reponse, "Mon espace Mizane")
        self.assertContains(reponse, "Créer un compte")

    def test_barre_mobile_connecte_montre_mon_compte(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(reverse("parcours:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Mon compte")
        self.assertNotContains(reponse, "Créer un compte")

    def test_questions_domaine(self):
        reponse = self.client.get(
            reverse("parcours:questions_domaine", args=["test"])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Question de test numero 1")
        self.assertContains(reponse, AVERTISSEMENT)

    def test_domaine_introuvable(self):
        reponse = self.client.get(
            reverse("parcours:questions_domaine", args=["absent"])
        )
        self.assertEqual(reponse.status_code, 404)

    def test_detail_anonyme_lecture_seule(self):
        """Sans compte, le parcours se lit mais ne se coche pas :
        aucune progression n'est creee."""
        reponse = self.client.get(
            reverse(
                "parcours:detail_parcours",
                args=[self.question.id],
            )
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Etape un de test")
        self.assertContains(reponse, "piece deux de test")
        self.assertContains(reponse, "Point de test 1")
        self.assertContains(reponse, "Point de test 8")
        self.assertContains(reponse, "Connecte-toi")
        self.assertContains(reponse, AVERTISSEMENT)
        self.assertEqual(Parcours.objects.count(), 0)

    def test_detail_connecte_cree_parcours(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(
            reverse(
                "parcours:detail_parcours",
                args=[self.question.id],
            )
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "0 sur 5")
        parcours = Parcours.objects.get(
            utilisateur=self.utilisateur, question=self.question
        )
        self.assertEqual(parcours.total_a_cocher(), 5)
        self.assertFalse(parcours.termine)

    def test_cocher_toutes_les_etapes(self):
        """Critere 4.3-1 : toutes les etapes sont cochables, le
        parcours complet se termine."""
        self.client.force_login(self.utilisateur)
        self.client.get(
            reverse(
                "parcours:detail_parcours",
                args=[self.question.id],
            )
        )
        parcours = Parcours.objects.get(
            utilisateur=self.utilisateur, question=self.question
        )
        reponse = self.client.post(
            reverse("parcours:cocher_parcours", args=[parcours.id]),
            {"etapes": ["0", "1", "2"], "pieces": ["0", "1"]},
        )
        self.assertEqual(reponse.status_code, 302)
        parcours.refresh_from_db()
        self.assertEqual(parcours.etapes_cochees, [0, 1, 2])
        self.assertEqual(parcours.pieces_cochees, [0, 1])
        self.assertEqual(parcours.nombre_coches(), 5)
        self.assertTrue(parcours.termine)
        reponse = self.client.get(
            reverse(
                "parcours:detail_parcours",
                args=[self.question.id],
            )
        )
        self.assertContains(reponse, "5 sur 5")
        self.assertContains(reponse, "Parcours termin")

    def test_cocher_partiel_puis_reprise(self):
        """Un parcours partiel se reprend : les cases deja
        cochees restent cochees."""
        self.client.force_login(self.utilisateur)
        self.client.get(
            reverse(
                "parcours:detail_parcours",
                args=[self.question.id],
            )
        )
        parcours = Parcours.objects.get(
            utilisateur=self.utilisateur, question=self.question
        )
        self.client.post(
            reverse("parcours:cocher_parcours", args=[parcours.id]),
            {"etapes": ["1"], "pieces": []},
        )
        reponse = self.client.get(
            reverse(
                "parcours:detail_parcours",
                args=[self.question.id],
            )
        )
        self.assertContains(reponse, "1 sur 5")
        parcours.refresh_from_db()
        self.assertFalse(parcours.termine)

    def test_cocher_indice_hors_liste_ignore(self):
        self.client.force_login(self.utilisateur)
        self.client.get(
            reverse(
                "parcours:detail_parcours",
                args=[self.question.id],
            )
        )
        parcours = Parcours.objects.get(
            utilisateur=self.utilisateur, question=self.question
        )
        self.client.post(
            reverse("parcours:cocher_parcours", args=[parcours.id]),
            {"etapes": ["0", "99", "abc"], "pieces": ["-1"]},
        )
        parcours.refresh_from_db()
        self.assertEqual(parcours.etapes_cochees, [0])
        self.assertEqual(parcours.pieces_cochees, [])

    def test_cocher_parcours_autre_utilisateur_refuse(self):
        autre = _creer_utilisateur("autre@test.ma")
        parcours = Parcours.objects.create(
            utilisateur=autre, question=self.question
        )
        self.client.force_login(self.utilisateur)
        reponse = self.client.post(
            reverse("parcours:cocher_parcours", args=[parcours.id]),
            {"etapes": ["0"]},
        )
        self.assertEqual(reponse.status_code, 404)

    def test_cocher_sans_compte_redirige(self):
        parcours = Parcours.objects.create(
            utilisateur=self.utilisateur, question=self.question
        )
        reponse = self.client.post(
            reverse("parcours:cocher_parcours", args=[parcours.id]),
            {"etapes": ["0"]},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/se-connecter/", reponse.url)

    def test_parcours_points_vides(self):
        """Points 4 et 5 vides : aucun element invente, le
        parcours affiche quand meme la reponse en 8 points."""
        question = creer_question("", "", numero=2)
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(
            reverse("parcours:detail_parcours", args=[question.id])
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucune")
        self.assertContains(reponse, "Point de test 1")
        parcours = Parcours.objects.get(
            utilisateur=self.utilisateur, question=question
        )
        self.assertEqual(parcours.total_a_cocher(), 0)
        self.assertFalse(parcours.termine)
