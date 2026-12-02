"""Tests du point I7 (page admin du tableau de bord G3, lot I)."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from communs.constantes import DOSSIER_NOUVEAU, ROLE_ADMIN, ROLE_CITOYEN
from communaute.models import Idee, Vote
from comptes.models import Citoyen, Utilisateur
from corpus.models import Domaine, QuestionVerifiee
from dossiers.models import DossierF8
from moteur.models import HistoriqueRecherche, STATUT_REPONSE


class TestPageAdminTableauBordG3I7(TestCase):
    """Verifie la restriction admin, l'affichage des agregats et l'absence de donnees personnelles."""

    def setUp(self):
        self.admin_user = Utilisateur.objects.create_user(
            email="admin.i7@example.com",
            password="MotDePasseTest123!",
            role=ROLE_ADMIN,
        )
        self.citoyen_user = Utilisateur.objects.create_user(
            email="citoyen.i7@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.citoyen_user,
            nom_complet="Citoyen Confidentiel I7",
            telephone="+212699999999",
            ville="Fes",
        )
        self.domaine = Domaine.objects.create(
            slug="travail-i7",
            nom="Travail I7",
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question I7",
        )
        HistoriqueRecherche.objects.create(
            utilisateur=self.citoyen_user,
            question_texte="Question privee ne devant pas apparaitre",
            question_selectionnee=self.question,
            statut_reponse=STATUT_REPONSE,
        )
        DossierF8.objects.create(
            citoyen=self.citoyen,
            titre="Titre confidentiel dossier I7",
            ville="Fes",
            faits_resumes="Faits confidentiels I7",
            statut=DOSSIER_NOUVEAU,
            date_limite_acceptation=timezone.now() + timedelta(hours=72),
        )
        idee = Idee.objects.create(
            auteur=self.citoyen_user,
            titre_court="Idee I7",
            texte_original="Texte confidentiel idee I7",
            domaine=self.domaine,
            statut=Idee.STATUT_PUBLIEE,
        )
        Vote.objects.create(idee=idee, votant=self.citoyen_user)
        self.url = reverse("moteur:page_admin_tableau_bord_g3")

    def test_acces_refuse_anonyme_et_citoyen(self):
        rep_anon = self.client.get(self.url)
        self.assertEqual(rep_anon.status_code, 401)

        self.client.force_login(self.citoyen_user)
        rep_cit = self.client.get(self.url)
        self.assertEqual(rep_cit.status_code, 403)

    def test_page_admin_affiche_agregats_et_masque_donnees_personnelles(self):
        self.client.force_login(self.admin_user)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Fes")
        self.assertContains(reponse, "Travail I7")
        self.assertNotContains(reponse, "citoyen.i7@example.com")
        self.assertNotContains(reponse, "Citoyen Confidentiel I7")
        self.assertNotContains(reponse, "Question privee ne devant pas apparaitre")
        self.assertNotContains(reponse, "Titre confidentiel dossier I7")
