"""Tests des decisions figees des points 15 et 16 (20 novembre
2026) : grille de credits Bourse et seuils de la Boite a Idees.

Point 15 : publier une note coute 5 credits ; quotas inclus
mensuels par palier (1 : 10, 2 : 30, 3 : 100) ; pack de
50 credits a 99 DH TTC ; debit inclus d'abord, achetes ensuite.

Point 16 : 10 votes actifs maximum par compte ; seuil
d'examen a 15 votes ; priorite a 50 votes ; file d'examen.
"""
from django.test import TestCase

from communaute.models import Idee
from communaute.services_bourse import (
    crediter_pack_credits_bourse,
    publier_note_bourse,
    solde_credits_bourse,
)
from communaute.services_idees import idees_a_examiner, voter_pour_idee
from comptes.models import Avocat, Citoyen, Utilisateur
from corpus.models import ArticleBO, Domaine

MOT_DE_PASSE = "MotDePasseTest123!"


def creer_utilisateur(email, role="citoyen"):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    if role == "citoyen":
        Citoyen.objects.create(
            utilisateur=utilisateur, nom_complet="Citoyen Test"
        )
    return utilisateur


def creer_avocat(email, palier=1, verifie=True):
    utilisateur = creer_utilisateur(email, role="avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Maitre Test Credits",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
        justificatif_barreau_verifie=verifie,
    )


class CreditsBourseTests(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="famille", nom="Famille"
        )
        self.article = ArticleBO.objects.create(
            loi_numero="Loi 70-03",
            loi_nom="Code de la famille",
            article_numero="128",
            texte_arabe="النص الرسمي",
            bo_numero="BO 5184",
        )

    def _publier(self, avocat):
        return publier_note_bourse(
            avocat.utilisateur,
            self.domaine,
            self.article,
            "Casablanca",
            "Note de test",
            "Contenu de la note de test.",
        )

    def test_quotas_inclus_par_palier(self):
        for palier, attendu in ((1, 10), (2, 30), (3, 100)):
            avocat = creer_avocat(f"p{palier}@example.ma", palier=palier)
            solde = solde_credits_bourse(avocat.utilisateur)
            self.assertEqual(solde["statut"], "OK")
            self.assertEqual(solde["inclus_mensuel"], attendu)
            self.assertEqual(solde["total"], attendu)
            self.assertEqual(solde["cout_publication"], 5)

    def test_publication_debite_les_inclus(self):
        avocat = creer_avocat("p1@example.ma", palier=1)
        premiere = self._publier(avocat)
        self.assertEqual(premiere["statut"], "PUBLIEE")
        self.assertEqual(premiere["credits_restants"], 5)
        deuxieme = self._publier(avocat)
        self.assertEqual(deuxieme["credits_restants"], 0)
        troisieme = self._publier(avocat)
        self.assertEqual(troisieme["statut"], "REFUSE")
        self.assertEqual(troisieme["credits_restants"], 0)

    def test_pack_puis_debit_sur_les_achetes(self):
        avocat = creer_avocat("pack@example.ma", palier=1)
        self._publier(avocat)
        self._publier(avocat)
        credit = crediter_pack_credits_bourse(avocat.utilisateur)
        self.assertEqual(credit["statut"], "CREDITE")
        self.assertEqual(credit["credits_ajoutes"], 50)
        self.assertEqual(credit["total"], 50)
        publication = self._publier(avocat)
        self.assertEqual(publication["statut"], "PUBLIEE")
        self.assertEqual(publication["credits_restants"], 45)
        solde = solde_credits_bourse(avocat.utilisateur)
        self.assertEqual(solde["credits_achetes"], 45)
        self.assertEqual(solde["inclus_restants"], 0)

    def test_citoyen_sans_acces_au_solde(self):
        citoyen = creer_utilisateur("citoyen@example.ma")
        self.assertEqual(
            solde_credits_bourse(citoyen)["statut"], "REFUSE"
        )
        self.assertEqual(
            crediter_pack_credits_bourse(citoyen)["statut"], "REFUSE"
        )


class SeuilsIdeesTests(TestCase):
    def setUp(self):
        self.auteur = creer_utilisateur("auteur@example.ma")
        self.domaine = Domaine.objects.create(
            slug="famille", nom="Famille"
        )

    def _idee_publiee(self, titre):
        return Idee.objects.create(
            auteur=self.auteur,
            texte_original=titre,
            categorie=Idee.CATEGORIE_OUTIL_CALCUL,
            domaine=self.domaine,
            statut=Idee.STATUT_PUBLIEE,
            titre_court=titre,
        )

    def _votant(self, numero):
        return creer_utilisateur(f"votant{numero}@example.ma")

    def test_limite_dix_votes_actifs(self):
        votant = self._votant(1)
        idees = [self._idee_publiee(f"Idee {i}") for i in range(11)]
        for idee in idees[:10]:
            resultat = voter_pour_idee(idee, votant)
            self.assertEqual(resultat["statut"], "VOTE_ENREGISTRE")
        onzieme = voter_pour_idee(idees[10], votant)
        self.assertEqual(onzieme["statut"], "REFUSE")
        # Re-voter une idee deja soutenue ne consomme rien.
        encore = voter_pour_idee(idees[0], votant)
        self.assertEqual(encore["statut"], "DEJA_VOTE")

    def test_seuil_examen_a_quinze_votes(self):
        idee = self._idee_publiee("Idee populaire")
        dernier = None
        for numero in range(1, 16):
            dernier = voter_pour_idee(idee, self._votant(numero))
        self.assertEqual(dernier["compteur_votes"], 15)
        self.assertTrue(dernier["seuil_examen_atteint"])
        self.assertFalse(dernier["prioritaire"])
        file_examen = idees_a_examiner()
        self.assertEqual(len(file_examen), 1)
        self.assertEqual(file_examen[0]["idee_id"], idee.pk)
        self.assertFalse(file_examen[0]["prioritaire"])

    def test_priorite_a_cinquante_votes(self):
        idee = self._idee_publiee("Idee tres populaire")
        autre = self._idee_publiee("Idee a quinze")
        for numero in range(1, 51):
            voter_pour_idee(idee, self._votant(100 + numero))
        for numero in range(1, 16):
            voter_pour_idee(autre, self._votant(200 + numero))
        file_examen = idees_a_examiner()
        self.assertEqual(len(file_examen), 2)
        self.assertEqual(file_examen[0]["idee_id"], idee.pk)
        self.assertTrue(file_examen[0]["prioritaire"])
        self.assertEqual(file_examen[1]["idee_id"], autre.pk)

    def test_sous_le_seuil_absente_de_la_file(self):
        idee = self._idee_publiee("Idee discrete")
        voter_pour_idee(idee, self._votant(7))
        self.assertEqual(idees_a_examiner(), [])
