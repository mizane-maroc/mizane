"""Tests du service E2 (jauge deterministe Pret a Plaider)."""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from comptes.models import Citoyen, Utilisateur
from corpus.models import Domaine, QuestionVerifiee
from dossiers.models import Coffre, Piece, TraceGenerationPacte
from dossiers.services_e2 import calculer_jauge_pret_a_plaider_e2
from parcours.models import Parcours, VerificationF10


class JaugePretAPlaiderE2Tests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="citoyen.e2@mizane.ma",
            password="MotDePasseValide123!",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.utilisateur,
            nom_complet="Amina Bennani",
        )
        self.domaine = Domaine.objects.create(
            slug="travail",
            nom="Droit du travail",
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Rupture du contrat de travail",
            points={
                "1": {"fr": "Faits juridiques."},
                "2": {"fr": "Code du travail."},
                "3": {"fr": "Conditions."},
                "4": {"fr": "1. Etape une. 2. Etape deux."},
                "5": {"fr": "1. Piece une. 2. Piece deux."},
                "6": {"fr": "Delai de recours."},
                "7": {"fr": "Tribunal social."},
                "8": {"fr": "Conserver les preuves."},
            },
        )

    def test_dossier_vide_donne_score_minimal_et_liste_manquants(self):
        res1 = calculer_jauge_pret_a_plaider_e2(
            self.citoyen, self.question, pacte_applicable=True
        )
        res2 = calculer_jauge_pret_a_plaider_e2(
            self.citoyen, self.question, pacte_applicable=True
        )
        self.assertEqual(res1["score"], 0)
        self.assertEqual(res1, res2)
        self.assertFalse(res1["pret"])
        categories = {m["categorie"] for m in res1["manquants"]}
        self.assertEqual(
            categories,
            {"etape_parcours", "piece_parcours", "coffre", "verification_f10", "pacte"},
        )

    def test_dossier_complet_atteint_100_et_aucun_manquant(self):
        parcours = Parcours.objects.create(
            utilisateur=self.utilisateur,
            question=self.question,
            etapes_cochees=[0, 1],
            pieces_cochees=[0, 1],
        )
        coffre = Coffre.objects.create(citoyen=self.citoyen)
        for idx in (1, 2):
            Piece.objects.create(
                coffre=coffre,
                fichier=SimpleUploadedFile(f"doc{idx}.pdf", b"%PDF-1.4 test"),
                nom_fichier=f"doc{idx}.pdf",
                source=Piece.SOURCE_COFFRE,
            )
        VerificationF10.objects.create(
            utilisateur=self.utilisateur,
            question=self.question,
            reponses={
                "e0": VerificationF10.CHOIX_CONTROLE,
                "e1": VerificationF10.CHOIX_CONTROLE,
                "p0": VerificationF10.CHOIX_CONTROLE,
                "p1": VerificationF10.CHOIX_SANS_OBJET,
            },
        )
        TraceGenerationPacte.objects.create(
            parcours=parcours,
            utilisateur=self.utilisateur,
            url_bo_cible="https://www.sgg.gov.ma/BO/FR/2004/BO_5210_Fr.pdf",
            langue="fr",
            sha256_pdf="a" * 64,
        )

        resultat = calculer_jauge_pret_a_plaider_e2(
            self.citoyen, self.question, pacte_applicable=True
        )
        self.assertEqual(resultat["score"], 100)
        self.assertTrue(resultat["pret"])
        self.assertEqual(resultat["manquants"], [])
