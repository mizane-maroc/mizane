"""Tests du wording du Controleur / Traducteur par destinataire
(defaut 3, test avocat live 2026-12-09) : accents corrects dans
les alertes citoyen et avocat, wording avocat a la 3e personne
sans "vous" adresse au lecteur, feu ROUGE maintenu sur les
clauses abusives, et page controleur avocat qui affiche le
wording avocat."""
import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from communaute.services_traducteur import (
    CLAUSES_A_RISQUE,
    analyser_clauses_avant_signature,
)
from comptes.models import Avocat

TEXTE_ABUSIF = (
    "Le fournisseur se reserve le droit de modifier unilateralement "
    "le prix. Le client renonce a tout recours devant les tribunaux. "
    "Le fournisseur est exonere de toute responsabilite, meme en cas "
    "de faute grave."
)

# Formes sans accent qui ne doivent plus apparaitre dans aucune
# alerte francaise (citoyen ou avocat).
FORMES_SANS_ACCENT_INTERDITES = (
    "exoneration",
    "exonere",
    "exoneree",
    "meme",
    "reserve",
    "responsabilite",
    "retractation",
    "competence",
    "denoncez",
    "denonciation",
    "versee",
    "preavis",
    "verifiez",
    "delai",
    "lies",
    "limitee",
    "unilaterale",
    "immediate",
    "reclamations",
    "duree",
    "degage",
    "dechargee",
    "a saisir",
    "a faire verifier",
)


def _assert_accents_corrects(cas_test, texte):
    for forme in FORMES_SANS_ACCENT_INTERDITES:
        if " " in forme:
            cas_test.assertNotIn(
                forme, texte, f"forme sans accent dans : {texte}"
            )
        else:
            cas_test.assertIsNone(
                re.search(r"\b" + forme + r"\b", texte),
                f"forme sans accent '{forme}' dans : {texte}",
            )


class TraducteurDestinataireTests(TestCase):
    def test_accents_corrects_dans_toutes_les_alertes_citoyen(self):
        for cle, info in CLAUSES_A_RISQUE.items():
            with self.subTest(clause=cle):
                _assert_accents_corrects(self, info["alerte_fr"])

    def test_accents_corrects_dans_toutes_les_alertes_avocat(self):
        for cle, info in CLAUSES_A_RISQUE.items():
            with self.subTest(clause=cle):
                self.assertIn("alerte_avocat", info)
                self.assertTrue(info["alerte_avocat"])
                _assert_accents_corrects(self, info["alerte_avocat"])

    def test_alertes_citoyen_avec_accents_sur_exemples_precis(self):
        par_cle = {
            "renonce a tout recours": "vous renoncez à saisir le tribunal",
            "exoneration de responsabilite": (
                "s'exonère de sa responsabilité, même"
            ),
            "meme en cas de faute grave": (
                "l'exonération s'applique même en cas de faute grave"
            ),
            "se reserve le droit de modifier": "se réserve le droit",
            "competence exclusive": "Compétence exclusive",
            "tacite reconduction": "dénoncez pas à temps",
            "aucun droit de retractation": "rétractation",
            "limitation de responsabilite": "responsabilité : vérifiez",
            "acompte non remboursable": "versée",
            "decharge de toute responsabilite": (
                "déchargée de toute responsabilité"
            ),
        }
        for cle, attendu in par_cle.items():
            with self.subTest(clause=cle):
                self.assertIn(attendu, CLAUSES_A_RISQUE[cle]["alerte_fr"])

    def test_destinataire_citoyen_par_defaut(self):
        resultat = analyser_clauses_avant_signature(TEXTE_ABUSIF)
        self.assertEqual(resultat["destinataire"], "citoyen")
        self.assertEqual(resultat["feu"], "ROUGE")
        for alerte in resultat["clauses_detectees"]:
            self.assertIn("alerte_fr", alerte)
            self.assertNotIn("alerte_avocat", alerte)

    def test_destinataire_avocat_texte_professionnel_troisieme_personne(self):
        resultat = analyser_clauses_avant_signature(
            TEXTE_ABUSIF, destinataire="avocat"
        )
        self.assertEqual(resultat["destinataire"], "avocat")
        self.assertEqual(resultat["feu"], "ROUGE")
        self.assertTrue(resultat["clauses_detectees"])
        for alerte in resultat["clauses_detectees"]:
            with self.subTest(clause=alerte["clause_detectee"]):
                texte = alerte["alerte_avocat"]
                self.assertTrue(texte)
                self.assertIn("le client", texte)
                self.assertIn("conseiller le client", texte)
                for mot in ("vous", "votre", "vos", "vérifiez"):
                    self.assertIsNone(
                        re.search(r"\b" + mot + r"\b", texte, re.IGNORECASE),
                        f"2e personne '{mot}' dans l'alerte avocat : {texte}",
                    )

    def test_alertes_avocat_avec_accents_sur_exemples_precis(self):
        par_cle = {
            "renonce a tout recours": "le client renonce à saisir",
            "exoneration de responsabilite": (
                "s'exonère de sa responsabilité, même"
            ),
            "meme en cas de faute grave": (
                "l'exonération s'applique même en cas de faute grave"
            ),
            "se reserve le droit de modifier": "se réserve le droit",
            "competence exclusive": "Compétence exclusive",
        }
        resultat = analyser_clauses_avant_signature(
            TEXTE_ABUSIF, destinataire="avocat"
        )
        par_clause = {
            alerte["clause_detectee"]: alerte["alerte_avocat"]
            for alerte in resultat["clauses_detectees"]
        }
        for cle, attendu in par_cle.items():
            with self.subTest(clause=cle):
                self.assertIn(attendu, CLAUSES_A_RISQUE[cle]["alerte_avocat"])
                if cle in par_clause:
                    self.assertIn(attendu, par_clause[cle])

    def test_feu_rouge_maintenu_sur_les_trois_clauses_abusives(self):
        for destinataire in ("citoyen", "avocat"):
            with self.subTest(destinataire=destinataire):
                resultat = analyser_clauses_avant_signature(
                    TEXTE_ABUSIF, destinataire=destinataire
                )
                self.assertEqual(resultat["feu"], "ROUGE")
                cles = {
                    alerte["clause_detectee"]
                    for alerte in resultat["clauses_detectees"]
                }
                self.assertIn("modifier unilateralement", cles)
                self.assertIn("renonce a tout recours", cles)
                self.assertIn("exonere de toute responsabilite", cles)
                self.assertIn("meme en cas de faute grave", cles)

    def test_destinataire_invalide_rejete(self):
        with self.assertRaises(ValueError):
            analyser_clauses_avant_signature(TEXTE_ABUSIF, destinataire="juge")


def _creer_avocat(email):
    utilisateur = get_user_model().objects.create_user(
        email=email, password="MotDePasseTest123", role="avocat"
    )
    Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        justificatif_barreau_verifie=True,
    )
    return utilisateur


class ControleurAvocatVueTests(TestCase):
    def test_page_controleur_avocat_affiche_le_wording_avocat(self):
        utilisateur = _creer_avocat("avocat-controleur@example.com")
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("dossiers:page_controleur_avocat"),
            {"texte": TEXTE_ABUSIF},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Résultat du contrôle")
        self.assertContains(reponse, "le client renonce à saisir")
        self.assertContains(reponse, "exonérée de toute responsabilité")
        self.assertContains(reponse, "conseiller le client avant signature")
        self.assertNotContains(reponse, "vous renoncez à saisir")
        self.assertNotContains(reponse, "a saisir le tribunal")
        self.assertNotContains(reponse, "exoneration")
        alertes = reponse.context["resultat"]["clauses_detectees"]
        self.assertTrue(alertes)
        for alerte in alertes:
            self.assertIn("alerte_avocat", alerte)

    def test_page_controleur_citoyen_garde_le_wording_citoyen(self):
        utilisateur = get_user_model().objects.create_user(
            email="citoyen-controleur@example.com",
            password="MotDePasseTest123",
        )
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("dossiers:page_controleur_citoyen"),
            {"texte": TEXTE_ABUSIF},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Résultat du contrôle")
        self.assertContains(reponse, "vous renoncez à saisir le tribunal")
        alertes = reponse.context["resultat"]["clauses_detectees"]
        self.assertTrue(alertes)
        for alerte in alertes:
            self.assertNotIn("alerte_avocat", alerte)
