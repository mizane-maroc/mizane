"""Tests des modeles communaute : Idee, Vote, NoteBourse."""
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase

from communaute.models import Idee, NoteBourse, Vote
from comptes.models import Avocat
from corpus.models import Domaine

Utilisateur = get_user_model()


def creer_utilisateur(email="auteur@example.com"):
    utilisateur = Utilisateur(email=email)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def creer_avocat(email="avocat-bourse@example.com"):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Bourse",
        ville="Rabat",
        barreau="Rabat",
        palier=2,
    )


class IdeeTests(TestCase):
    def test_creation_defauts(self):
        auteur = creer_utilisateur()
        idee = Idee.objects.create(
            auteur=auteur,
            texte_original="Une idee pour ameliorer Mizane.",
        )
        self.assertEqual(idee.statut, "privee")
        self.assertEqual(idee.mur, "citoyens")
        self.assertEqual(idee.nombre_votes, 0)
        self.assertEqual(idee.titre_court, "")
        self.assertIsNone(idee.date_validation)
        self.assertIn("auteur", Idee.DONNEES_PERSONNELLES)
        self.assertIn("texte_original", Idee.DONNEES_PERSONNELLES)

    def test_mettre_a_jour_votes(self):
        auteur = creer_utilisateur()
        idee = Idee.objects.create(
            auteur=auteur, texte_original="Idee a compter."
        )
        votant = creer_utilisateur("votant@example.com")
        Vote.objects.create(idee=idee, votant=votant)
        idee.refresh_from_db()
        self.assertEqual(idee.nombre_votes, 1)
        idee.mettre_a_jour_votes()
        self.assertEqual(idee.nombre_votes, 1)


class VoteTests(TestCase):
    def setUp(self):
        self.auteur = creer_utilisateur()
        self.idee = Idee.objects.create(
            auteur=self.auteur, texte_original="Idee a voter."
        )
        self.votant = creer_utilisateur("votant2@example.com")

    def test_creation_et_compteur(self):
        Vote.objects.create(idee=self.idee, votant=self.votant)
        self.idee.refresh_from_db()
        self.assertEqual(self.idee.nombre_votes, 1)

    def test_un_seul_vote_par_compte_et_par_idee(self):
        Vote.objects.create(idee=self.idee, votant=self.votant)
        with self.assertRaises(IntegrityError):
            Vote.objects.create(idee=self.idee, votant=self.votant)

    def test_suppression_decremente_le_compteur(self):
        vote = Vote.objects.create(idee=self.idee, votant=self.votant)
        vote.delete()
        self.idee.refresh_from_db()
        self.assertEqual(self.idee.nombre_votes, 0)

    def test_marquage_donnees_personnelles(self):
        self.assertIn("votant", Vote.DONNEES_PERSONNELLES)


class NoteBourseTests(TestCase):
    def test_creation_defauts(self):
        avocat = creer_avocat()
        note = NoteBourse.objects.create(
            avocat=avocat,
            titre="Note de jurisprudence",
            contenu="Contenu de la note.",
        )
        self.assertEqual(note.statut, "brouillon")
        self.assertIsNone(note.domaine)
        self.assertIsNone(note.date_publication)
        self.assertIn("avocat", NoteBourse.DONNEES_PERSONNELLES)

    def test_creation_avec_domaine(self):
        avocat = creer_avocat()
        domaine = Domaine.objects.create(
            slug="famille", nom="Famille"
        )
        note = NoteBourse.objects.create(
            avocat=avocat,
            titre="Note domainee",
            domaine=domaine,
            contenu="Contenu.",
            statut=NoteBourse.STATUT_PUBLIE,
        )
        self.assertEqual(note.domaine, domaine)
        self.assertEqual(note.statut, "publie")
