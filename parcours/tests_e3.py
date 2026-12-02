"""Tests du service E3 (premier pas avocat)."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from comptes.models import Citoyen, Utilisateur
from corpus.models import Domaine, QuestionVerifiee
from dossiers.models import DossierF8, Piece
from parcours.models import Parcours, VerificationF10
from parcours.services_e3 import construire_premier_pas_avocat_e3


class PremierPasAvocatE3Tests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="citoyen.e3@mizane.ma",
            password="MotDePasseValide123!",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.utilisateur,
            nom_complet="Youssef Alami",
        )
        self.domaine = Domaine.objects.create(
            slug="travail",
            nom="Droit du travail",
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Non-paiement de salaire",
            points={
                "1": {"fr": "Le salaire doit etre verse a echeance."},
                "2": {"fr": "Code du travail."},
                "3": {"fr": "Contrat valide."},
                "4": {"fr": "1. Relever les bulletins. 2. Mettre en demeure."},
                "5": {"fr": "1. Contrat de travail. 2. Releves bancaires."},
                "6": {"fr": "Prescription biennale."},
                "7": {"fr": "Inspection du travail."},
                "8": {"fr": "Conserver les justificatifs."},
            },
        )
        self.parcours = Parcours.objects.create(
            utilisateur=self.utilisateur,
            question=self.question,
            etapes_cochees=[0],
            pieces_cochees=[0],
        )
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            titre="Salaires impayes mars-avril",
            ville="Casablanca",
            faits_resumes="Deux mois de salaire non verses.",
            textes_applicables=["Loi 65-99, art. 362"],
        )
        Piece.objects.create(
            dossier=self.dossier,
            fichier=SimpleUploadedFile("contrat.pdf", b"%PDF-1.4 contrat"),
            nom_fichier="contrat.pdf",
            nature="Contrat de travail",
            numero_bordereau=1,
        )

    def test_construction_page_structuree_sans_invention(self):
        VerificationF10.objects.create(
            utilisateur=self.utilisateur,
            question=self.question,
            reponses={
                "e0": VerificationF10.CHOIX_CONTROLE,
                "p0": VerificationF10.CHOIX_CONTROLE,
            },
        )
        page = construire_premier_pas_avocat_e3(
            self.parcours, dossier=self.dossier
        )
        self.assertEqual(
            page["faits"]["faits_resumes_dossier"],
            "Deux mois de salaire non verses.",
        )
        self.assertEqual(
            page["faits"]["explication_corpus"],
            "Le salaire doit etre verse a echeance.",
        )
        self.assertEqual(len(page["pieces"]["pieces_dossier"]), 1)
        self.assertEqual(
            page["pieces"]["pieces_dossier"][0]["nom_fichier"], "contrat.pdf"
        )
        cles_questions = [q["cle"] for q in page["questions_avocat"]]
        self.assertEqual(cles_questions, ["e1", "p1"])
        textes_autorises = {
            "Relever les bulletins",
            "Mettre en demeure",
            "Contrat de travail",
            "Releves bancaires",
        }
        for q in page["questions_avocat"]:
            self.assertIn(q["texte"], textes_autorises)

    def test_refuse_dossier_autre_utilisateur(self):
        autre_user = Utilisateur.objects.create_user(
            email="autre.e3@mizane.ma",
            password="MotDePasseValide123!",
        )
        autre_citoyen = Citoyen.objects.create(
            utilisateur=autre_user,
            nom_complet="Autre Citoyen",
        )
        autre_dossier = DossierF8.objects.create(
            citoyen=autre_citoyen,
            titre="Dossier tiers",
            faits_resumes="Faits tiers.",
        )
        with self.assertRaises(ValueError):
            construire_premier_pas_avocat_e3(
                self.parcours, dossier=autre_dossier
            )
