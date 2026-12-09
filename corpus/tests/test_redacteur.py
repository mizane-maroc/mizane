"""Tests du redacteur : les champs saisis remplissent les variables
des modeles (anciens et bilingues), sans placeholder brut restant."""
from django.test import TestCase
from django.urls import reverse

from corpus.models import ModeleActe

TEXTE_ANCIEN = (
    "{ville}, le {date}\n\nDe : {nom_expediteur}, {adresse_expediteur}\n"
    "A : {nom_destinataire}, {adresse_destinataire}\n\n"
    "Objet : {objet_du_litige}\n\nLes faits : {faits}.\n\n"
    "Je vous mets en demeure de {demande_precise}, dans un delai de "
    "{delai} jours.\n\n{nom_expediteur}\n{signature}"
)
TEXTE_SIMPLE = (
    "{ville}, le {date}\n\n{nom}\n\nObjet : {objet}\n\nFaits : {faits}.\n\n"
    "Pieces : {pieces}."
)
TEXTE_ARABE = "{ville} {nom} {objet} {faits}"


class RedacteurTests(TestCase):
    def setUp(self):
        self.ancien = ModeleActe.objects.create(
            type_acte="mise_en_demeure",
            domaine_modele="autre",
            texte_modele=TEXTE_ANCIEN,
            statut="actif",
        )
        self.simple = ModeleActe.objects.create(
            type_acte="mise_en_demeure",
            domaine_modele="baux",
            texte_modele=TEXTE_SIMPLE,
            texte_modele_ar=TEXTE_ARABE,
            statut="actif",
        )
        self.url = reverse("corpus:page_redacteur")

    def _preparer(self, modele, **champs):
        donnees = {
            "modele": str(modele.id),
            "langue_modele": "fr",
            "nom": "",
            "adresse": "",
            "ville": "",
            "date": "",
            "objet": "",
            "destinataire_nom": "",
            "destinataire_adresse": "",
            "demande": "",
            "delai": "",
            "tribunal": "",
            "numero_dossier": "",
            "qualite_partie": "",
            "arguments": "",
            "moyens": "",
            "acte_adverse": "",
            "faits": "",
            "pieces": "",
            "en_tete_nom": "Cabinet Test",
            "en_tete_adresse": "Casablanca",
            "en_tete_telephone": "0612345678",
            "en_tete_courriel": "cabinet@test.ma",
            "en_tete_barreau": "Casablanca",
        }
        donnees.update(champs)
        return self.client.post(self.url, donnees)

    def test_modele_ancien_rempli_sans_placeholder(self):
        # Lot 2 (test avocat live 2026-12-08) : le texte genere ne
        # doit plus garder {nom_expediteur}, {objet_du_litige}...
        reponse = self._preparer(
            self.ancien,
            nom="Karim Bennis",
            adresse="12 rue des Fleurs, Casablanca",
            ville="Casablanca",
            date="08/12/2026",
            objet="loyer impaye",
            destinataire_nom="Youssef Alami",
            destinataire_adresse="5 avenue Zerktouni, Casablanca",
            demande="payer les loyers dus",
            delai="15",
            faits="trois mois de loyer impayes",
        )
        self.assertEqual(reponse.status_code, 200)
        apercu = reponse.context["apercu"]
        self.assertIn("Karim Bennis", apercu)
        self.assertIn("12 rue des Fleurs, Casablanca", apercu)
        self.assertIn("Youssef Alami", apercu)
        self.assertIn("loyer impaye", apercu)
        self.assertIn("payer les loyers dus", apercu)
        self.assertIn("15 jours", apercu)
        self.assertNotIn("{", apercu)
        self.assertNotIn("}", apercu)

    def test_modele_simple_rempli(self):
        reponse = self._preparer(
            self.simple,
            nom="Karim Bennis",
            ville="Casablanca",
            date="08/12/2026",
            objet="loyer impaye",
            faits="trois mois impayes",
            pieces="contrat de bail",
        )
        self.assertEqual(reponse.status_code, 200)
        apercu = reponse.context["apercu"]
        self.assertIn("Karim Bennis", apercu)
        self.assertIn("contrat de bail", apercu)
        self.assertNotIn("{", apercu)

    def test_variables_vides_signalees(self):
        reponse = self._preparer(self.ancien, nom="Karim Bennis")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("variables restent vides", reponse.context["message"])
        self.assertIn("objet_du_litige", reponse.context["message"])

    def test_modele_arabe_texte_francais_signale(self):
        reponse = self._preparer(
            self.simple,
            langue_modele="ar",
            nom="Karim Bennis",
            ville="Casablanca",
            objet="loyer impaye",
            faits="trois mois impayes en francais",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(
            "n'est pas traduit automatiquement",
            reponse.context["message"],
        )
