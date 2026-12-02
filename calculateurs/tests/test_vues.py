"""Tests des vues et de l'API des calculateurs, et de l'enregistrement
dans dossiers.Calcul."""
import json
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase

from comptes.models import JetonAPI
from dossiers.models import Calcul

Utilisateur = get_user_model()

AVERTISSEMENT = settings.MIZANE_AVERTISSEMENT["fr"]


def creer_utilisateur(email="citoyen@example.com"):
    utilisateur = Utilisateur(email=email, role="citoyen")
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


class PagesTestCase(TestCase):
    """Ecrans HTML : avertissement permanent sur chaque ecran."""

    def test_index_200_liste_fermee_et_avertissement(self):
        reponse = self.client.get("/calculateurs/")
        self.assertEqual(reponse.status_code, 200)
        # L'apostrophe de l'avertissement est echappee en HTML
        # (&#x27;) : on verifie une sous-chaine sans apostrophe.
        self.assertContains(
            reponse,
            "Information juridique generale. Elle ne remplace pas "
            "la consultation",
        )
        self.assertContains(reponse, "Mise en demeure")
        self.assertContains(reponse, "Code penal, art. 481")
        self.assertContains(reponse, "loi 18-00, art. 59 bis 11")
        self.assertContains(reponse, "DOC, art. 389, point 4")
        self.assertContains(reponse, "DOC, art. 106")

    def test_page_delais_200_et_avertissement(self):
        reponse = self.client.get("/calculateurs/delais/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            "Information juridique generale. Elle ne remplace pas "
            "la consultation",
        )

    def test_page_indemnite_200_et_avertissement(self):
        reponse = self.client.get("/calculateurs/indemnite/")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            "Information juridique generale. Elle ne remplace pas "
            "la consultation",
        )

    def test_post_delais_cas_reference(self):
        reponse = self.client.post(
            "/calculateurs/delais/",
            {"date_depart": "2026-11-17", "delai": "mise_en_demeure"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "17 decembre 2026")
        self.assertContains(reponse, "Code penal, art. 481")

    def test_post_delais_date_vide_aucun_resultat(self):
        # Critere 4.4-9 : aucun resultat, aucun plantage.
        reponse = self.client.post(
            "/calculateurs/delais/",
            {"date_depart": "", "delai": "mise_en_demeure"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Date limite :")
        self.assertContains(reponse, "Indique une date de depart")

    def test_post_indemnite_cas_reference(self):
        reponse = self.client.post(
            "/calculateurs/indemnite/",
            {
                "salaire_mensuel": "6000",
                "anciennete_annees": "8",
                "anciennete_mois": "0",
                "contrat": "cdi",
                "faute_grave": "non",
                "delegue": "non",
                "abusif": "non",
                "categorie": "",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "28 699,30 DH")
        self.assertContains(reponse, "912")
        self.assertContains(reponse, "190,67")


class ApiTestCase(TestCase):
    """API JSON : memes regles que les ecrans HTML."""

    def setUp(self):
        utilisateur = creer_utilisateur(email="api@example.com")
        _jeton, self.cle_jeton = JetonAPI.emettre(utilisateur)

    def _entete_jeton(self):
        """En-tete Authorization du jeton API de test."""
        return {"HTTP_AUTHORIZATION": f"Token {self.cle_jeton}"}

    def test_api_sans_jeton_401(self):
        reponse = self.client.post(
            "/calculateurs/api/delais/",
            json.dumps(
                {
                    "date_depart": "2026-11-17",
                    "delai": "mise_en_demeure",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(reponse.status_code, 401)
        self.assertIn("Token", reponse.json()["detail"])

    def test_api_liste_delais_4(self):
        reponse = self.client.get("/calculateurs/api/delais/liste/")
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(len(donnees["delais"]), 4)
        self.assertEqual(donnees["avertissement"], AVERTISSEMENT)

    def test_api_delais_cas_reference(self):
        reponse = self.client.post(
            "/calculateurs/api/delais/",
            json.dumps(
                {
                    "date_depart": "2026-11-17",
                    "delai": "mise_en_demeure",
                }
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        resultat = reponse.json()["resultat"]
        self.assertEqual(resultat["date_limite"], "2026-12-17")
        self.assertEqual(resultat["reference"], "Code penal, art. 481")

    def test_api_delais_date_vide(self):
        reponse = self.client.post(
            "/calculateurs/api/delais/",
            json.dumps({"delai": "mise_en_demeure"}),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertIsNone(reponse.json()["resultat"])

    def test_api_delais_inconnu_400(self):
        reponse = self.client.post(
            "/calculateurs/api/delais/",
            json.dumps(
                {"date_depart": "2026-11-17", "delai": "delai_invente"}
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)

    def test_api_indemnite_cas_reference(self):
        reponse = self.client.post(
            "/calculateurs/api/indemnite/",
            json.dumps(
                {
                    "salaire_mensuel": 6000,
                    "anciennete_annees": 8,
                    "anciennete_mois": 0,
                    "contrat": "cdi",
                    "faute_grave": False,
                    "delegue": False,
                    "abusif": False,
                }
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        resultat = reponse.json()["resultat"]
        self.assertEqual(resultat["montant_indemnite"], "28699.30")
        self.assertEqual(
            resultat["montant_indemnite_texte"], "28 699,30 DH"
        )

    def test_api_indemnite_non_cdi(self):
        reponse = self.client.post(
            "/calculateurs/api/indemnite/",
            json.dumps(
                {
                    "salaire_mensuel": 6000,
                    "anciennete_annees": 8,
                    "anciennete_mois": 0,
                    "contrat": "autre",
                    "faute_grave": False,
                    "delegue": False,
                    "abusif": False,
                }
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        resultat = reponse.json()["resultat"]
        self.assertFalse(resultat["applicable"])
        self.assertEqual(
            resultat["message"],
            "Ce bareme vaut pour le CDI. "
            "Pour un autre contrat, consulte un avocat.",
        )

    def test_api_indemnite_entrees_invalides_400(self):
        reponse = self.client.post(
            "/calculateurs/api/indemnite/",
            json.dumps(
                {
                    "salaire_mensuel": 0,
                    "anciennete_annees": 8,
                    "anciennete_mois": 0,
                    "contrat": "cdi",
                    "faute_grave": False,
                    "delegue": False,
                    "abusif": False,
                }
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)


class EnregistrementTestCase(TestCase):
    """Enregistrement dans dossiers.Calcul : seulement si connecte
    ET demande explicite. Sans compte, rien n'est stocke."""

    def test_anonyme_rien_enregistre(self):
        self.client.post(
            "/calculateurs/delais/",
            {
                "date_depart": "2026-11-17",
                "delai": "mise_en_demeure",
                "enregistrer": "on",
            },
        )
        self.assertEqual(Calcul.objects.count(), 0)

    def test_connecte_sans_case_rien_enregistre(self):
        creer_utilisateur()
        self.client.login(
            username="citoyen@example.com", password="motdepasse123"
        )
        self.client.post(
            "/calculateurs/delais/",
            {"date_depart": "2026-11-17", "delai": "mise_en_demeure"},
        )
        self.assertEqual(Calcul.objects.count(), 0)

    def test_connecte_avec_case_enregistre(self):
        utilisateur = creer_utilisateur()
        self.client.login(
            username="citoyen@example.com", password="motdepasse123"
        )
        self.client.post(
            "/calculateurs/delais/",
            {
                "date_depart": "2026-11-17",
                "delai": "mise_en_demeure",
                "enregistrer": "on",
            },
        )
        self.assertEqual(Calcul.objects.count(), 1)
        calcul = Calcul.objects.get()
        self.assertEqual(calcul.utilisateur, utilisateur)
        self.assertEqual(calcul.type_calcul, Calcul.TYPE_DELAI)
        self.assertEqual(
            calcul.resultat["date_limite"], "2026-12-17"
        )

    def test_api_connecte_enregistre_indemnite(self):
        utilisateur = creer_utilisateur()
        _jeton, cle_jeton = JetonAPI.emettre(utilisateur)
        self.client.login(
            username="citoyen@example.com", password="motdepasse123"
        )
        self.client.post(
            "/calculateurs/api/indemnite/",
            json.dumps(
                {
                    "salaire_mensuel": 6000,
                    "anciennete_annees": 8,
                    "anciennete_mois": 0,
                    "contrat": "cdi",
                    "faute_grave": False,
                    "delegue": False,
                    "abusif": False,
                    "enregistrer": True,
                }
            ),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Token {cle_jeton}",
        )
        self.assertEqual(Calcul.objects.count(), 1)
        calcul = Calcul.objects.get()
        self.assertEqual(calcul.utilisateur, utilisateur)
        self.assertEqual(calcul.type_calcul, Calcul.TYPE_INDEMNITE)
        self.assertEqual(
            calcul.resultat["montant_indemnite"], "28699.30"
        )


class ZeroTiretTestCase(TestCase):
    """Regle 0 tiret cadratin et 0 tiret demi-cadratin dans tout le
    code ecrit par l'equipe pour ce module (services, vues, formulaires,
    urls, gabarits, tests). Les caracteres sont compares par leurs
    echappements unicode, jamais ecrits en litteral."""

    def test_aucun_tiret_dans_le_module(self):
        # Caracteres construits a l'execution (chr), pour ne laisser
        # ni le caractere litteral ni sa sequence d'echappement dans
        # le code source : le grep de verification du README passe
        # sinon en faux positif sur ce fichier de test.
        interdits = [chr(0x2014), chr(0x2013)]
        base = Path(__file__).resolve().parent.parent
        fichiers = list(base.rglob("*.py")) + list(
            base.rglob("*.html")
        )
        fautifs = []
        for fichier in fichiers:
            if "__pycache__" in str(fichier):
                continue
            contenu = fichier.read_text(encoding="utf-8")
            for caractere in interdits:
                if caractere in contenu:
                    fautifs.append(str(fichier))
        self.assertEqual(fautifs, [])
