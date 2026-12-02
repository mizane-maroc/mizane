"""Tests du mode MRE (Lot 2)."""
import html

from django.test import TestCase
from django.urls import reverse

from corpus.models import Domaine, QuestionVerifiee

AVERTISSEMENT = "ne remplace pas la consultation d'un avocat"
LIBELLE_DEPOT = "Mizane ne depose rien pour l'utilisateur."


def _contenu(reponse):
    """Contenu HTML de la reponse, avec les entites decodees."""
    return html.unescape(reponse.content.decode("utf-8"))


def creer_domaine_mre():
    domaine = Domaine.objects.create(slug="mre", nom="Droits des MRE")
    questions = {
        2: "Faut-il s'inscrire au consulat ?",
        13: "La procuration faite au consulat : est-elle valable "
        "au Maroc ?",
        33: "Acheter un bien au Maroc depuis l'etranger : par ou "
        "commencer ?",
        46: "Divorce prononce a l'etranger : est-il reconnu au "
        "Maroc ?",
    }
    for numero, intitule in questions.items():
        QuestionVerifiee.objects.create(
            domaine=domaine, numero=numero, intitule=intitule
        )
    return domaine


class MreVuesTests(TestCase):
    def test_accueil_affiche_libelle_depot_exact(self):
        """Sans promesse de depot par Mizane : libelle exact."""
        reponse = self.client.get(reverse("mre:accueil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(LIBELLE_DEPOT, _contenu(reponse))
        self.assertIn(AVERTISSEMENT, _contenu(reponse))

    def test_accueil_sans_corpus_signale_honnetement(self):
        reponse = self.client.get(reverse("mre:accueil"))
        self.assertContains(reponse, "non disponible")
        self.assertIn(LIBELLE_DEPOT, _contenu(reponse))

    def test_accueil_lit_contenu_dans_corpus(self):
        """Le contenu est lu dans le corpus, jamais ecrit en dur."""
        creer_domaine_mre()
        reponse = self.client.get(reverse("mre:accueil"))
        self.assertEqual(reponse.status_code, 200)
        contenu = _contenu(reponse)
        self.assertIn("Droits des MRE", contenu)
        self.assertIn("4 questions", contenu)
        self.assertIn("La procuration faite au consulat", contenu)
        self.assertIn("Acheter un bien au Maroc", contenu)
        self.assertIn("Divorce prononce a l'etranger", contenu)

    def test_accueil_themes_documents_procuration_depot_distance(self):
        creer_domaine_mre()
        reponse = self.client.get(reverse("mre:accueil"))
        contenu = _contenu(reponse)
        self.assertIn("Documents", contenu)
        self.assertIn("Procuration", contenu)
        self.assertIn("Depot a distance", contenu)
        self.assertIn("Faut-il s'inscrire au consulat", contenu)

    def test_accueil_renvoie_vers_parcours_f3_par_lien(self):
        """Le parcours MRE reutilise les ecrans F3 par lien, sans
        dupliquer leur code."""
        creer_domaine_mre()
        reponse = self.client.get(reverse("mre:accueil"))
        self.assertContains(reponse, "/parcours/domaine/mre/")
        self.assertContains(reponse, "/parcours/")
        self.assertContains(
            reponse, "Suivre le parcours guide MRE (F3)"
        )

    def test_accueil_liens_questions_vers_moteur(self):
        creer_domaine_mre()
        reponse = self.client.get(reverse("mre:accueil"))
        question = QuestionVerifiee.objects.get(numero=13)
        self.assertContains(
            reponse, f"/recherche/questions/{question.id}/"
        )

    def test_accueil_blocs_mre_affiches(self):
        creer_domaine_mre()
        reponse = self.client.get(reverse("mre:accueil"))
        self.assertContains(reponse, "Bloc B")
        self.assertContains(reponse, "Services consulaires")
        self.assertContains(reponse, "Bloc D")
        self.assertContains(reponse, "Propriete immobiliere au Maroc")
