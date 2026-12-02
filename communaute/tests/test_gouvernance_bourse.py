"""Tests de gouvernance qualite de la Bourse."""

from django.contrib.auth import get_user_model
from django.test import TestCase

from communaute.models import NoteBourse, SignalementNoteBourse
from communaute.services_bourse import (
    REGLES_GOUVERNANCE_BOURSE,
    corriger_note_bourse,
    lister_notes_bourse_espace_prive,
    marquer_note_relue,
    publier_note_bourse,
    retirer_note_bourse,
    signaler_note_bourse,
)
from comptes.models import Avocat, Citoyen
from corpus.models import Domaine

Utilisateur = get_user_model()


def creer_avocat(email):
    utilisateur = Utilisateur.objects.create_user(
        email=email, password="MotDePasseTest123!", role="avocat"
    )
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Gouvernance",
        ville="Casablanca",
        barreau="Casablanca",
        palier=2,
        justificatif_barreau_verifie=True,
    )


class TestGouvernanceBourse(TestCase):
    def setUp(self):
        self.auteur = creer_avocat("auteur-gouv@example.ma")
        self.rapporteur = creer_avocat("rapporteur-gouv@example.ma")
        self.admin = Utilisateur.objects.create_user(
            email="admin-gouv@example.ma",
            password="MotDePasseTest123!",
            role="admin",
        )
        self.domaine = Domaine.objects.create(slug="gouv", nom="Gouvernance")
        publier_note_bourse(
            self.auteur.utilisateur,
            self.domaine,
            None,
            "TPI Casablanca",
            "Note a controler",
            "Contenu initial.",
        )
        self.note = NoteBourse.objects.get()

    def test_signalement_passe_en_relecture_et_liste_affiche_statut(self):
        resultat = signaler_note_bourse(
            self.rapporteur.utilisateur,
            self.note,
            SignalementNoteBourse.MOTIF_OBSOLETE,
            "Texte a mettre a jour",
        )
        self.assertEqual(resultat["statut"], "SIGNALE")
        self.note.refresh_from_db()
        self.assertEqual(
            self.note.statut_relecture, NoteBourse.RELECTURE_EN_RELECTURE
        )
        liste = lister_notes_bourse_espace_prive(self.auteur.utilisateur)
        self.assertEqual(liste["regles_gouvernance"], REGLES_GOUVERNANCE_BOURSE)
        self.assertEqual(liste["notes"][0]["signalements_ouverts"], 1)
        self.assertEqual(
            liste["notes"][0]["statut_relecture"],
            NoteBourse.RELECTURE_EN_RELECTURE,
        )

    def test_correction_auteur_puis_relecture_admin(self):
        signaler_note_bourse(
            self.rapporteur.utilisateur,
            self.note,
            SignalementNoteBourse.MOTIF_INEXACT,
        )
        resultat = corriger_note_bourse(
            self.auteur.utilisateur,
            self.note,
            "Note corrigee",
            "Contenu corrige.",
        )
        self.assertEqual(resultat["statut"], "CORRIGEE")
        self.note.refresh_from_db()
        self.assertEqual(self.note.titre, "Note corrigee")
        self.assertIsNotNone(self.note.date_mise_a_jour_contenu)
        resultat = marquer_note_relue(self.note, self.admin)
        self.assertEqual(resultat["statut"], "RELUE")
        self.assertEqual(
            SignalementNoteBourse.objects.filter(
                statut=SignalementNoteBourse.STATUT_OUVERT
            ).count(),
            0,
        )

    def test_retrait_admin_sort_de_la_liste(self):
        resultat = retirer_note_bourse(self.note, self.admin, "Donnee sensible")
        self.assertEqual(resultat["statut"], "RETIREE")
        liste = lister_notes_bourse_espace_prive(self.auteur.utilisateur)
        self.assertEqual(liste["total"], 0)
