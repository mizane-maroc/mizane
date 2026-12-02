"""Tests du point G3 (tableau de bord de la demande juridique reelle par ville et domaine, lot G, P2)."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from communs.constantes import DOSSIER_NOUVEAU, ROLE_CITOYEN
from communaute.models import Idee, Vote
from comptes.models import Citoyen, Utilisateur
from corpus.models import Domaine, QuestionVerifiee
from dossiers.models import DossierF8
from moteur.models import HistoriqueRecherche, STATUT_JE_NE_SAIS_PAS, STATUT_REPONSE
from moteur.services_tableau_bord_g3 import construire_tableau_bord_demande_g3


class TestTableauBordDemandeG3(TestCase):
    """Verifie la deduction de la ville depuis Citoyen, l'absence de ville sans compte et l'agregation."""

    def setUp(self):
        self.domaine = Domaine.objects.create(slug="immobilier-g3", nom="Immobilier G3")
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Achat immobilier au Maroc",
        )
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.g3@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Hicham Idrissi",
            ville="Tanger",
        )

        HistoriqueRecherche.objects.create(
            utilisateur=self.user_citoyen,
            question_texte="Question depuis Tanger",
            question_selectionnee=self.question,
            statut_reponse=STATUT_REPONSE,
        )
        HistoriqueRecherche.objects.create(
            utilisateur=None,
            question_texte="Recherche anonyme sans compte",
            question_selectionnee=None,
            statut_reponse=STATUT_JE_NE_SAIS_PAS,
        )

        self.dossier_f8 = DossierF8.objects.create(
            citoyen=self.citoyen,
            titre="Dossier F8 Tanger",
            ville="Tanger",
            faits_resumes="Faits test G3",
            statut=DOSSIER_NOUVEAU,
            date_limite_acceptation=timezone.now() + timedelta(hours=72),
        )

        self.idee = Idee.objects.create(
            auteur=self.user_citoyen,
            titre_court="Idee immobilier",
            texte_original="Texte idee",
            domaine=self.domaine,
            statut=Idee.STATUT_PUBLIEE,
        )
        Vote.objects.create(idee=self.idee, votant=self.user_citoyen)

    def test_agregation_par_ville_et_domaine_et_recherche_sans_compte(self):
        tb = construire_tableau_bord_demande_g3()
        self.assertEqual(tb["recherches_sans_compte"], 1)
        self.assertIn("Tanger", tb["par_ville"])
        self.assertEqual(tb["par_ville"]["Tanger"]["recherches_total"], 1)
        self.assertEqual(tb["par_ville"]["Tanger"]["dossiers_f8_non_acceptes"], 1)

        dom_stats = tb["par_domaine"]["immobilier-g3"]
        self.assertEqual(dom_stats["recherches_selectionnees"], 1)
        self.assertEqual(dom_stats["idees"], 1)
        self.assertEqual(dom_stats["votes"], 1)
        self.assertEqual(len(tb["dossiers_f8_non_acceptes"]), 1)
