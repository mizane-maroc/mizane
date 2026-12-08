"""Tests des pages HTML fonctionnelles : crise, idées, bourse, passeport."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from communaute.models import Idee, NoteBourse, SessionCrise
from comptes.models import Avocat, Citoyen
from corpus.models import Domaine
from dossiers.models import Passeport

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


def creer_utilisateur(email, role="citoyen"):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    if role == "citoyen":
        Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Citoyen Test")
    return utilisateur


@override_settings(MIZANE_ACCES_OUVERT=False)
class PagesFonctionnellesTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen.pages@example.ma")
        self.avocat_user = creer_utilisateur("avocat.pages@example.ma", role="avocat")
        self.avocat = Avocat.objects.create(
            utilisateur=self.avocat_user,
            nom_complet="Maître Test Pages",
            ville="Casablanca",
            barreau="Casablanca",
            palier=2,
            justificatif_barreau_verifie=True,
        )
        self.domaine = Domaine.objects.create(slug="travail-pages", nom="Travail Pages")

    def test_crise_connecte_enregistre_session(self):
        self.client.force_login(self.citoyen)
        reponse = self.client.post(
            reverse("communaute:page_crise"),
            {
                "code": "SOS_1_CONTROLE_POLICE",
                "etape": "3",
                "langue": "fr",
                "pieces": ["Identité et coordonnées de l'avocat contacté et heure de l'appel"],
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Session crise enregistrée")
        self.assertEqual(SessionCrise.objects.count(), 1)

    def test_idee_soumise_reste_privee(self):
        self.client.force_login(self.citoyen)
        reponse = self.client.post(
            reverse("communaute:page_idees"),
            {
                "categorie": Idee.CATEGORIE_QUESTION_LOI,
                "domaine_id": str(self.domaine.pk),
                "description": "Question manquante sur les délais",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        idee = Idee.objects.get()
        self.assertEqual(idee.statut, Idee.STATUT_PRIVEE)

    def test_bourse_avocat_verifie_publie(self):
        self.client.force_login(self.avocat_user)
        reponse = self.client.post(
            reverse("communaute:page_bourse"),
            {
                "titre": "Note test",
                "juridiction": "TPI Casablanca",
                "domaine_id": str(self.domaine.pk),
                "contenu": "Contenu de jurisprudence",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(NoteBourse.objects.count(), 1)

    def _creer_note_bourse_publiee(self):
        return NoteBourse.objects.create(
            avocat=self.avocat,
            titre="Note privee Bourse",
            contenu="Contenu prive Bourse",
            juridiction="TPI Casablanca",
            domaine=self.domaine,
            statut=NoteBourse.STATUT_PUBLIE,
            date_publication=timezone.now(),
        )

    def test_bourse_html_masque_notes_aux_non_verifies(self):
        self._creer_note_bourse_publiee()
        reponse = self.client.get(reverse("communaute:page_bourse"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Note privee Bourse")
        self.assertNotContains(reponse, "Contenu prive Bourse")
        self.assertNotContains(reponse, "Maître Test Pages")

        self.client.force_login(self.citoyen)
        reponse = self.client.get(reverse("communaute:page_bourse"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Note privee Bourse")
        self.assertNotContains(reponse, "Contenu prive Bourse")
        self.assertNotContains(reponse, "Maître Test Pages")

        avocat_non_verifie_user = creer_utilisateur(
            "avocat.non.verifie.pages@example.ma", role="avocat"
        )
        Avocat.objects.create(
            utilisateur=avocat_non_verifie_user,
            nom_complet="Avocat Non Verifie",
            ville="Casablanca",
            barreau="Casablanca",
            palier=2,
            justificatif_barreau_verifie=False,
        )
        self.client.force_login(avocat_non_verifie_user)
        reponse = self.client.get(reverse("communaute:page_bourse"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Note privee Bourse")
        self.assertNotContains(reponse, "Contenu prive Bourse")
        self.assertNotContains(reponse, "Maître Test Pages")

    def test_bourse_affiche_le_solde_personnel_de_l_avocat(self):
        # Defaut 5 (test avocat live 2026-12-08) : la page
        # n'affichait que le texte generique "Credits inclus 10,
        # 30 ou 100", jamais le solde de l'avocat connecte.
        self.client.force_login(self.avocat_user)
        reponse = self.client.get(reverse("communaute:page_bourse"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Ton solde : 30 crédit(s)")
        self.assertContains(reponse, "30 inclus ce mois-ci")

    def test_bourse_html_avocat_verifie_voit_auteur_et_disclaimer(self):
        self._creer_note_bourse_publiee()
        self.client.force_login(self.avocat_user)
        reponse = self.client.get(reverse("communaute:page_bourse"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Note privee Bourse")
        self.assertContains(reponse, "Maître Test Pages")
        self.assertContains(reponse, "Barreau de Casablanca")
        self.assertIn(
            "Opinion de son auteur, Mizane ne la vérifie pas et ne l'endosse pas.",
            reponse.content.decode("utf-8").replace("&#x27;", "'"),
        )

    def test_passeport_citoyen_brouillon_et_pret(self):
        self.client.force_login(self.citoyen)
        reponse = self.client.post(
            reverse("dossiers:page_passeport"),
            {
                "personne_confiance_nom": "Personne Test",
                "personne_confiance_contact": "0600000000",
                "membres_famille": "Épouse\nFils",
                "inventaire_patrimoine": "Appartement Casablanca",
                "situation_familiale": "Marié",
                "action": "pret",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        passeport = Passeport.objects.get()
        self.assertEqual(passeport.statut, Passeport.STATUT_PRET)
