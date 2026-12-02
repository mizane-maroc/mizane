"""Tests du service H6 (matrice croisee pieces et arguments adverses, paliers 2 et 3)."""
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from communs.constantes import (
    ARTICLE_EN_VIGUEUR,
    PALIER_1,
    PALIER_2,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
)
from comptes.models import Avocat, Citoyen, Utilisateur
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from dossiers.models import DossierF8, Piece
from dossiers.services_h6 import construire_matrice_arguments_pieces_h6
from parcours.models import ArgumentMiroir, VerificationF10


@override_settings(MIZANE_ACCES_OUVERT=False)
class MatriceCroiseePiecesArgumentsH6Tests(TestCase):
    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.h6@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Hicham Benjelloun",
        )

        self.user_avocat_p2 = Utilisateur.objects.create_user(
            email="avocat.p2.h6@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        self.avocat_p2 = Avocat.objects.create(
            utilisateur=self.user_avocat_p2,
            nom_complet="Me Zineb Alami",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
        )

        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat_p2,
            titre="Litige execution et clauses",
            faits_resumes="Requete adverse invoquant des articles et clauses.",
            consentement=True,
        )
        Piece.objects.create(
            dossier=self.dossier,
            fichier=SimpleUploadedFile("piece1.pdf", b"%PDF-1.4\n%%EOF"),
            nom_fichier="piece1.pdf",
            source=Piece.SOURCE_CHECK_LIST_F3,
            numero_bordereau=1,
        )

        self.domaine = Domaine.objects.create(
            slug="travail-h6",
            nom="Travail",
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question test H6",
            points={
                "4": {"fr": "1. Verifier les pieces"},
                "5": {"fr": "1. Contrat de travail"},
            },
        )
        self.article_bo = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="53",
            statut=ARTICLE_EN_VIGUEUR,
            traduction_francaise="Article 53 du Code du travail.",
        )
        ArgumentMiroir.objects.create(
            question=self.question,
            ordre=1,
            argument="Contestation de l'anciennete declaree.",
            preuve_a_reunir="Bulletins de paie et contrat signes.",
            article=self.article_bo,
        )
        self.verif_f10 = VerificationF10.objects.create(
            utilisateur=self.user_citoyen,
            question=self.question,
            reponses={},
        )

    def test_matrice_croisee_associe_articles_pieces_miroir_et_fiche_audience(self):
        requete_adverse = (
            "Le demandeur invoque l'article 53 et oppose une "
            "renonciation a tout recours."
        )
        res = construire_matrice_arguments_pieces_h6(
            dossier=self.dossier,
            avocat=self.avocat_p2,
            texte_requete_adverse=requete_adverse,
            verification_f10=self.verif_f10,
        )

        self.assertEqual(len(res["matrice"]), 1)
        ligne = res["matrice"][0]
        self.assertEqual(ligne["article_repere"], "art. 53")
        self.assertEqual(ligne["loi_numero"], "65-99")
        self.assertEqual(ligne["pieces_bordereau"][0]["numero_bordereau"], 1)
        self.assertEqual(res["analyse_traducteur"]["feu"], "ROUGE")
        self.assertGreaterEqual(
            len(res["fiche_audience"]["points_f10_a_controler"]), 1
        )
        self.assertEqual(
            res["fiche_audience"]["nombre_pieces_bordereau"], 1
        )

    def test_palier_1_refuse_permission_denied(self):
        avocat_p1 = Avocat.objects.create(
            utilisateur=Utilisateur.objects.create_user(
                email="avocat.p1.h6@mizane.ma",
                password="MotDePasseValide123!",
                role=ROLE_AVOCAT,
            ),
            nom_complet="Me Omar Tazi",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_1,
        )
        with self.assertRaises(PermissionDenied):
            construire_matrice_arguments_pieces_h6(
                dossier=self.dossier,
                avocat=avocat_p1,
                texte_requete_adverse="Article 53",
            )
