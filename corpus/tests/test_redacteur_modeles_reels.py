"""Tests du redacteur sur les 8 modeles reels : generation avec
tous les champs remplis (francais et arabe), sans placeholder
restant, sans point double, sans signature dupliquee, et avec
tous les champs inseres. Les textes verifies sont ceux de la
fixture (source relue a chaque demarrage), controles contre la
migration 0009 et le service des modeles bilingues."""
import gzip
import importlib.util
import json
from pathlib import Path

from django.test import TestCase
from django.urls import reverse

from corpus.models import ModeleActe
from corpus.services_modeles_bilingues import MODELES_BILINGUES

FIXTURE = (
    Path(__file__).resolve().parent.parent.parent
    / "fixtures"
    / "mizane-donnees.jsonl.gz"
)

CHAMPS_COMPLETS = {
    "nom": "Karim Bennis",
    "adresse": "12 rue des Fleurs, Casablanca",
    "ville": "Casablanca",
    "date": "08/12/2026",
    "objet": "loyer impaye.",
    "destinataire_nom": "Youssef Alami",
    "destinataire_adresse": "5 avenue Zerktouni, Casablanca",
    "demande": "payer les loyers dus",
    "delai": "15",
    "tribunal": "Tribunal de premiere instance de Casablanca",
    "numero_dossier": "2026/1234",
    "qualite_partie": "demandeur",
    "arguments": "le bail est clair",
    "moyens": "l'article 5 du bail",
    "acte_adverse": "requete du 01/11/2026",
    "faits": "trois mois de loyer impayes.",
    "pieces": "contrat de bail, quittances",
    "en_tete_nom": "Cabinet Test",
    "en_tete_adresse": "Casablanca",
    "en_tete_telephone": "0612345678",
    "en_tete_courriel": "cabinet@test.ma",
    "en_tete_barreau": "Casablanca",
}


def _textes_fixture():
    """Textes des modeles d'actes lus dans la fixture."""
    textes = {}
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as fichier:
        for ligne in fichier:
            objet = json.loads(ligne)
            if objet.get("model") != "corpus.modeleacte":
                continue
            champs = objet["fields"]
            textes[(champs["type_acte"], champs["domaine_modele"])] = (
                champs["texte_modele"],
                champs.get("texte_modele_ar") or "",
            )
    return textes


def _textes_migration():
    spec = importlib.util.spec_from_file_location(
        "migration_0009",
        Path(__file__).resolve().parent.parent
        / "migrations"
        / "0009_textes_modeles_redacteur.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.TEXTES_MODELES


class RedacteurModelesReelsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.textes = _textes_fixture()
        cls.modeles = {}
        for (type_acte, domaine), (texte_fr, texte_ar) in cls.textes.items():
            cls.modeles[(type_acte, domaine)] = ModeleActe.objects.create(
                type_acte=type_acte,
                domaine_modele=domaine,
                texte_modele=texte_fr,
                texte_modele_ar=texte_ar,
                statut="actif",
            )
        cls.url = reverse("corpus:page_redacteur")

    def _generer(self, modele, langue="fr"):
        donnees = {
            "modele": str(modele.id),
            "langue_modele": langue,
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
        }
        donnees.update(CHAMPS_COMPLETS)
        return self.client.post(self.url, donnees)

    def test_les_huit_modeles_generent_sans_placeholder_ni_point_double(self):
        self.assertEqual(len(self.modeles), 8)
        for cle, modele in self.modeles.items():
            with self.subTest(modele=cle):
                reponse = self._generer(modele)
                self.assertEqual(reponse.status_code, 200)
                apercu = reponse.context["apercu"]
                self.assertNotIn("{", apercu, cle)
                self.assertNotIn("}", apercu, cle)
                self.assertNotIn("..", apercu, cle)
                self.assertNotIn(
                    "Karim Bennis\nKarim Bennis", apercu, cle
                )

    def test_mise_en_demeure_utilise_objet_et_pieces(self):
        modele = self.modeles[("mise_en_demeure", "autre")]
        apercu = self._generer(modele).context["apercu"]
        self.assertIn("Objet : loyer impaye.", apercu)
        self.assertIn("les pièces suivantes : contrat de bail", apercu)
        self.assertIn("Youssef Alami", apercu)
        self.assertIn("15 jours", apercu)

    def test_conclusions_utilise_tous_les_champs(self):
        modele = self.modeles[("conclusions", "autre")]
        apercu = self._generer(modele).context["apercu"]
        for valeur in (
            "Tribunal de premiere instance de Casablanca",
            "2026/1234",
            "demandeur",
            "Youssef Alami",
            "5 avenue Zerktouni",
            "loyer impaye.",
            "requete du 01/11/2026",
            "le bail est clair",
            "l'article 5 du bail",
            "15 jours",
            "contrat de bail",
        ):
            self.assertIn(valeur, apercu)

    def test_requete_societe_bilingue_structuree_avec_accents(self):
        modele = self.modeles[("requete", "societe")]
        apercu = self._generer(modele).context["apercu"]
        self.assertIn("Requête en matière de droit des sociétés", apercu)
        for valeur in (
            "Tribunal de premiere instance de Casablanca",
            "2026/1234",
            "demandeur",
            "Youssef Alami",
            "loyer impaye.",
            "le bail est clair",
            "l'article 5 du bail",
            "requete du 01/11/2026",
            "15 jours",
            "contrat de bail",
        ):
            self.assertIn(valeur, apercu)

    def test_modeles_bilingues_generent_en_arabe(self):
        for cle in (
            ("requete", "moudawana"),
            ("mise_en_demeure", "travail"),
            ("mise_en_demeure", "baux"),
            ("requete", "societe"),
        ):
            with self.subTest(modele=cle):
                reponse = self._generer(self.modeles[cle], langue="ar")
                self.assertEqual(reponse.status_code, 200)
                apercu = reponse.context["apercu"]
                self.assertNotIn("{", apercu, cle)
                self.assertNotIn("..", apercu, cle)
                self.assertIn("Karim Bennis", apercu, cle)

    def test_valeur_avec_point_final_ne_donne_pas_de_point_double(self):
        modele = self.modeles[("mise_en_demeure", "autre")]
        reponse = self._generer(modele)
        apercu = reponse.context["apercu"]
        self.assertIn("trois mois de loyer impayes.", apercu)
        self.assertNotIn("impayes..", apercu)

    def test_fixture_migration_et_service_coherents(self):
        textes_migration = _textes_migration()
        self.assertEqual(set(textes_migration), set(self.textes))
        for cle, (texte_fr, texte_ar) in self.textes.items():
            self.assertEqual(textes_migration[cle][0], texte_fr, cle)
            self.assertEqual(textes_migration[cle][1], texte_ar, cle)
        for definition in MODELES_BILINGUES:
            cle = (definition["type_acte"], definition["domaine_modele"])
            self.assertEqual(
                definition["texte_modele"], self.textes[cle][0], cle
            )
            self.assertEqual(
                definition["texte_modele_ar"], self.textes[cle][1], cle
            )
