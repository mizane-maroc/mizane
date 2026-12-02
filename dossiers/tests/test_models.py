"""Tests des modeles dossiers : DossierF8, Piece, Coffre, Passeport,
Acte, Calcul, AlerteDelai."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from comptes.models import Avocat, Citoyen
from corpus.models import ModeleActe
from dossiers.models import (
    Acte,
    AlerteDelai,
    Calcul,
    Coffre,
    DossierF8,
    Passeport,
    Piece,
)

Utilisateur = get_user_model()


def creer_utilisateur(email, role="citoyen"):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def creer_citoyen(email="citoyen@example.com"):
    utilisateur = creer_utilisateur(email, "citoyen")
    return Citoyen.objects.create(
        utilisateur=utilisateur, nom_complet="Citoyen Test"
    )


def creer_avocat(email="avocat@example.com", palier=2):
    utilisateur = creer_utilisateur(email, "avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
    )


def creer_dossier(citoyen=None, avocat=None):
    citoyen = citoyen or creer_citoyen()
    avocat = avocat or creer_avocat()
    return DossierF8.objects.create(
        citoyen=citoyen,
        avocat=avocat,
        titre="Dossier test",
        faits_resumes="Faits resumes du dossier.",
        consentement=True,
        consentement_date=timezone.now(),
    )


class DossierF8Tests(TestCase):
    def test_creation_defauts(self):
        dossier = creer_dossier()
        self.assertEqual(dossier.statut, "nouveau")
        self.assertEqual(dossier.rappels_envoyes, [])
        self.assertEqual(dossier.textes_applicables, [])
        self.assertTrue(dossier.consentement)
        self.assertIn("Dossier test", str(dossier))

    def test_date_limite_envoi_plus_72h(self):
        dossier = creer_dossier()
        ecart = dossier.date_limite_acceptation - dossier.date_envoi
        self.assertEqual(ecart, timedelta(hours=72))

    def test_compteur_expire(self):
        dossier = creer_dossier()
        self.assertFalse(dossier.compteur_expire)
        dossier.date_limite_acceptation = timezone.now() - timedelta(
            hours=1
        )
        dossier.save()
        self.assertTrue(dossier.compteur_expire)

    def test_marquage_donnees_personnelles(self):
        for champ in ("citoyen", "faits_resumes", "consentement"):
            self.assertIn(champ, DossierF8.DONNEES_PERSONNELLES)


class PieceTests(TestCase):
    def test_piece_dossier(self):
        dossier = creer_dossier()
        piece = Piece.objects.create(
            dossier=dossier,
            fichier=SimpleUploadedFile("test.pdf", b"contenu"),
            nom_fichier="test.pdf",
            source=Piece.SOURCE_DOSSIER_F8,
            numero_bordereau=1,
        )
        self.assertEqual(piece.dossier, dossier)
        self.assertEqual(piece.taille_octets, 7)
        self.assertEqual(piece.format_fichier, "pdf")
        self.assertEqual(str(piece), "test.pdf")

    def test_piece_coffre(self):
        citoyen = creer_citoyen()
        coffre = Coffre.objects.create(citoyen=citoyen)
        piece = Piece.objects.create(
            coffre=coffre,
            fichier=SimpleUploadedFile("doc.docx", b"contenu"),
            nom_fichier="doc.docx",
            source=Piece.SOURCE_COFFRE,
        )
        self.assertEqual(piece.coffre, coffre)
        self.assertIsNone(piece.dossier)

    def test_piece_sans_dossier_ni_coffre_rejetee(self):
        piece = Piece(
            fichier=SimpleUploadedFile("test.pdf", b"contenu"),
            nom_fichier="test.pdf",
        )
        with self.assertRaises(ValidationError):
            piece.full_clean()

    def test_piece_dossier_et_coffre_rejetee(self):
        dossier = creer_dossier()
        coffre = Coffre.objects.create(citoyen=dossier.citoyen)
        piece = Piece(
            dossier=dossier,
            coffre=coffre,
            fichier=SimpleUploadedFile("test.pdf", b"contenu"),
            nom_fichier="test.pdf",
        )
        with self.assertRaises(ValidationError):
            piece.full_clean()

    def test_marquage_donnees_personnelles(self):
        for champ in ("fichier", "nom_fichier"):
            self.assertIn(champ, Piece.DONNEES_PERSONNELLES)


class CoffreTests(TestCase):
    def test_creation(self):
        citoyen = creer_citoyen()
        coffre = Coffre.objects.create(citoyen=citoyen)
        self.assertEqual(coffre.nom, "Coffre-fort")
        self.assertEqual(coffre.citoyen, citoyen)
        self.assertIn("citoyen", Coffre.DONNEES_PERSONNELLES)


class PasseportTests(TestCase):
    def test_creation_defauts(self):
        citoyen = creer_citoyen()
        passeport = Passeport.objects.create(
            citoyen=citoyen,
            membres_famille=["epouse", "fils"],
        )
        self.assertEqual(passeport.statut, "brouillon")
        self.assertEqual(passeport.membres_famille, ["epouse", "fils"])
        self.assertIsNone(passeport.avocat)
        self.assertIn("membres_famille", Passeport.DONNEES_PERSONNELLES)


class ActeTests(TestCase):
    def test_creation(self):
        avocat = creer_avocat()
        modele = ModeleActe.objects.create(
            type_acte=ModeleActe.TYPE_MISE_EN_DEMEURE,
            texte_modele="Modele de mise en demeure.",
        )
        acte = Acte.objects.create(
            avocat=avocat,
            modele=modele,
            donnees_injectees={"client": "Nom Client"},
            format_fichier=Acte.FORMAT_PDF,
        )
        self.assertEqual(acte.format_fichier, "pdf")
        self.assertFalse(acte.mention_affichee)
        self.assertIsNone(acte.dossier)
        self.assertIn("donnees_injectees", Acte.DONNEES_PERSONNELLES)


class CalculTests(TestCase):
    def test_creation_sans_compte(self):
        calcul = Calcul.objects.create(
            type_calcul=Calcul.TYPE_DELAI,
            entrees={"date_debut": "2026-11-01"},
            resultat={"delai_jours": 30},
        )
        self.assertIsNone(calcul.utilisateur)
        self.assertEqual(calcul.type_calcul, "delai")

    def test_creation_avec_compte_et_articles(self):
        from corpus.models import ArticleBO

        utilisateur = Utilisateur(email="calc@example.com")
        utilisateur.set_password("motdepasse123")
        utilisateur.save()
        article = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="53",
        )
        calcul = Calcul.objects.create(
            utilisateur=utilisateur,
            type_calcul=Calcul.TYPE_INDEMNITE,
            entrees={"salaire": 5000},
            resultat={"indemnite": 10000},
        )
        calcul.articles.add(article)
        self.assertEqual(calcul.articles.count(), 1)
        self.assertIn("entrees", Calcul.DONNEES_PERSONNELLES)


class AlerteDelaiTests(TestCase):
    def test_niveau_rouge_moins_48h(self):
        avocat = creer_avocat()
        alerte = AlerteDelai.objects.create(
            avocat=avocat,
            libelle="Delai de recours",
            date_limite=timezone.now() + timedelta(hours=24),
        )
        self.assertEqual(alerte.niveau, "rouge")

    def test_niveau_orange_3_a_7_jours(self):
        avocat = creer_avocat()
        alerte = AlerteDelai.objects.create(
            avocat=avocat,
            libelle="Delai de reponse",
            date_limite=timezone.now() + timedelta(days=5),
        )
        self.assertEqual(alerte.niveau, "orange")

    def test_niveau_normal_au_dela_7_jours(self):
        avocat = creer_avocat()
        alerte = AlerteDelai.objects.create(
            avocat=avocat,
            libelle="Delai lointain",
            date_limite=timezone.now() + timedelta(days=30),
        )
        self.assertEqual(alerte.niveau, "normal")

    def test_statut_defaut_actif(self):
        avocat = creer_avocat()
        alerte = AlerteDelai.objects.create(
            avocat=avocat,
            libelle="Delai test",
            date_limite=timezone.now() + timedelta(days=30),
        )
        self.assertEqual(alerte.statut, "active")
        self.assertIn("dossier", AlerteDelai.DONNEES_PERSONNELLES)
