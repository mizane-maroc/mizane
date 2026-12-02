"""Tests des corrections du 27 novembre 2026 (audit live et test 102 items)."""
import json

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from corpus.models import Domaine, QuestionVerifiee
from moteur.services import MoteurReponses


def _question(domaine, numero, intitule):
    return QuestionVerifiee.objects.create(
        domaine=domaine,
        numero=numero,
        intitule=intitule,
        points={"1": {"fr": "Texte de test."}},
    )


class CorrectionsRechercheTests(TestCase):
    def setUp(self):
        self.circulation = Domaine.objects.create(
            nom="Circulation", slug="circulation"
        )
        self.travail = Domaine.objects.create(
            nom="Accidents du travail",
            slug="accidents-travail-maladies-professionnelles",
        )
        _question(
            self.circulation,
            1,
            "Accident de vehicule : quelle indemnite pour la victime ?",
        )
        _question(
            self.travail,
            1,
            "Indemnite journaliere apres un accident du travail",
        )

    def test_cas_darija_tonobil_oriente_circulation(self):
        resultat = MoteurReponses().repondre(
            "derbatni tonobil o bghit ta3wid", langue="dar"
        )
        self.assertNotEqual(resultat["statut"], "je_ne_sais_pas")
        domaines = [
            proche["domaine"]
            for proche in resultat.get("questions_proches") or []
        ]
        if resultat.get("question"):
            domaines.append(resultat["question"]["domaine"])
        self.assertIn("circulation", domaines)

    def test_notes_internes_retirees(self):
        texte = (
            "Reponse utile. (Correction du 2026-11-05, audit "
            "interne : point revu.) Suite."
        )
        nettoye = MoteurReponses._retirer_notes_internes(texte)
        self.assertNotIn("audit interne", nettoye)
        self.assertIn("Reponse utile.", nettoye)


class CorrectionsPagesTests(TestCase):
    def test_titre_creation_compte_sans_script(self):
        reponse = self.client.get(reverse("comptes:page_inscription"))
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        titre = contenu.split("<title>")[1].split("</title>")[0]
        self.assertNotIn("<script>", titre)

    def test_langue_persiste_sur_bibliotheque(self):
        self.client.get("/parcours/?langue=ar")
        reponse = self.client.get(reverse("corpus:page_bibliotheque"))
        self.assertContains(reponse, 'dir="rtl"')

    def test_controleur_citoyen_connecte(self):
        utilisateur = get_user_model().objects.create_user(
            email="citoyen-test@example.com",
            password="MotDePasseTest123",
        )
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("dossiers:page_controleur_citoyen"),
            {"texte": "Clause de renonciation a tout recours."},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Résultat du contrôle")

    def test_controleur_lit_fichier_avant_confirmation(self):
        utilisateur = get_user_model().objects.create_user(
            email="citoyen-fichier@example.com",
            password="MotDePasseTest123",
        )
        self.client.force_login(utilisateur)
        fichier = SimpleUploadedFile(
            "document.txt",
            "Clause de renonciation a tout recours.".encode("utf-8"),
            content_type="text/plain",
        )
        reponse = self.client.post(
            reverse("dossiers:page_controleur_citoyen"),
            {"action": "extraire", "fichier": fichier},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Clause de renonciation")
        self.assertContains(reponse, "Je confirme que ce texte est correct")
        self.assertNotContains(reponse, "Résultat du contrôle")

        reponse = self.client.post(
            reverse("dossiers:page_controleur_citoyen"),
            {
                "action": "analyser",
                "texte": "Clause de renonciation a tout recours.",
                "extraction_en_cours": "1",
                "confirmer_texte": "1",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Résultat du contrôle")

    def test_voix_web_sans_jeton_api(self):
        reponse = self.client.post(
            reverse("voix:repondre_voix_web"),
            data=json.dumps(
                {"texte_corrige": "question de test", "langue": "fr"}
            ),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("statut", reponse.json())

    def test_diagnostic_affiche_un_resultat_lisible(self):
        reponse = self.client.get(
            reverse("parcours:page_diagnostic"),
            {"q": "mon proprietaire veut me sortir sans preavis"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "en_cours")
