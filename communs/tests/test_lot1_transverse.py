"""Tests transverses du lot 1 (2026-12-07) : defauts de l'audit
du 7 decembre 2026, hors voix 500 et performance (couverts par
voix/tests/test_voix.py et communs/tests/test_multilingue_strict.py).
"""
import base64
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase

from comptes.services_securite import nom_appareil_lisible
from comptes.totp import formater_secret, qr_code_base64
from corpus.models import Domaine, QuestionVerifiee
from moteur.services import MoteurReponses

RACINE = Path(__file__).resolve().parents[2]


def _points_test():
    points = {}
    for numero in range(1, 9):
        points[str(numero)] = {
            "fr": f"Point de test {numero}.",
            "ar": None,
            "dar": None,
            "en": None,
        }
    return points


class NomAppareilLisibleTestCase(TestCase):
    def test_chrome_windows(self):
        nom = nom_appareil_lisible(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0 Safari/537.36"
        )
        self.assertEqual(nom, "Chrome sur Windows")
        self.assertNotIn("Mozilla", nom)

    def test_safari_iphone(self):
        nom = nom_appareil_lisible(
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
            "Mobile/15E148 Safari/604.1"
        )
        self.assertEqual(nom, "Safari sur iPhone")

    def test_vide_et_inconnu(self):
        self.assertEqual(nom_appareil_lisible(""), "Appareil inconnu")
        self.assertEqual(nom_appareil_lisible(None), "Appareil inconnu")
        self.assertEqual(
            nom_appareil_lisible("QuelqueChose/1.0"),
            "Appareil inconnu",
        )


class TotpSansUriBruteTestCase(TestCase):
    def test_secret_formate_par_groupes(self):
        self.assertEqual(
            formater_secret("ABCDEFGHIJKLMNOP"), "ABCD EFGH IJKL MNOP"
        )

    def test_qr_code_png_valide(self):
        image = qr_code_base64(
            "otpauth://totp/Mizane:test@exemple.ma?secret=ABCDEFGH"
            "&issuer=Mizane&algorithm=SHA1&digits=6&period=30"
        )
        octets = base64.b64decode(image)
        self.assertTrue(octets.startswith(b"\x89PNG"))


class DomaineNomTestCase(TestCase):
    def test_rendre_expose_le_nom_du_domaine(self):
        domaine = Domaine.objects.create(
            slug="agriculture-monde-rural",
            nom="Agriculture et monde rural",
            nombre_questions=1,
        )
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=1,
            intitule="Question de test sur le bail de test",
            points=_points_test(),
        )
        rendu = MoteurReponses().rendre(question, "fr")
        self.assertEqual(rendu["domaine"], "agriculture-monde-rural")
        self.assertEqual(rendu["domaine_nom"], "Agriculture et monde rural")


class DefautsTransversesPagesTestCase(TestCase):
    def setUp(self):
        utilisateur = get_user_model().objects.create(
            email="citoyen-lot1@exemple.ma"
        )
        utilisateur.set_password("motdepasse-test-123")
        utilisateur.save()
        self.client.force_login(utilisateur)

    def test_pas_de_slug_brut_dans_la_recherche(self):
        domaine = Domaine.objects.create(
            slug="agriculture-monde-rural",
            nom="Agriculture et monde rural",
            nombre_questions=1,
        )
        QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=1,
            intitule="Question de test sur le bail de test",
            points=_points_test(),
        )
        reponse = self.client.get("/recherche/?q=bail&langue=fr")
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertNotIn("agriculture-monde-rural", contenu)
        self.assertIn("Agriculture et monde rural", contenu)

    def test_badges_sos_lisibles(self):
        reponse = self.client.get("/communaute/sos/?langue=fr")
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertNotIn("SOS_1_CONTROLE_POLICE", contenu)
        self.assertIn("SOS 1", contenu)

    def test_pas_de_puce_parasite_sur_les_etats_vides(self):
        for url in (
            "/parcours/mon-historique/?langue=fr",
            "/parcours/favoris/?langue=fr",
        ):
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, 'class="list-none"')

    def test_champ_fichier_traduit_sur_le_redacteur(self):
        reponse = self.client.get("/corpus/redacteur/?langue=fr")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Choisir un fichier")
        self.assertContains(reponse, "Aucun fichier choisi")
        self.assertContains(reponse, "data-champ-fichier")

    def test_champ_fichier_traduit_en_anglais(self):
        reponse = self.client.get("/corpus/redacteur/?langue=en")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Choose a file")
        self.assertContains(reponse, "No file chosen")

    def test_champ_date_dans_la_langue_du_site(self):
        reponse = self.client.get("/calculateurs/delais/?langue=fr")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'lang="fr-FR"')
        reponse = self.client.get("/calculateurs/delais/?langue=ar")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'lang="ar"')

    def test_pas_de_user_agent_brut_sur_la_page_securite(self):
        from datetime import timedelta

        from django.utils import timezone

        from comptes.models import AlerteConnexion, SessionUtilisateur

        utilisateur = get_user_model().objects.get(
            email="citoyen-lot1@exemple.ma"
        )
        agent_brut = (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        SessionUtilisateur.objects.create(
            utilisateur=utilisateur,
            cle_session="cle-test-lot1",
            appareil=agent_brut,
            date_expiration=timezone.now() + timedelta(days=1),
        )
        AlerteConnexion.objects.create(
            utilisateur=utilisateur,
            appareil=agent_brut,
            adresse_ip="127.0.0.1",
        )
        reponse = self.client.get("/comptes/securite/?langue=fr")
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertNotIn("Mozilla/5.0", contenu)
        self.assertNotIn("AppleWebKit", contenu)
        self.assertIn("Chrome sur Linux", contenu)

    def test_evaluer_avocat_affiche_le_nom_pas_le_courriel(self):
        from comptes.models import Avocat

        avocat_utilisateur = get_user_model().objects.create(
            email="avocat-lot1@exemple.ma"
        )
        Avocat.objects.create(
            utilisateur=avocat_utilisateur,
            nom_complet="Maitre Test Lot1",
            ville="Casablanca",
            barreau="Casablanca",
        )
        reponse = self.client.get("/comptes/evaluer-avocat/?langue=fr")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Maitre Test Lot1")
        self.assertNotContains(reponse, "avocat-lot1@exemple.ma")


class CorrectionsCssTestCase(TestCase):
    def test_regle_block_sans_marge_ni_remplissage(self):
        css = (RACINE / "static" / "css" / "mizane.css").read_text(
            encoding="utf-8"
        )
        self.assertNotIn(".block{", css)
        self.assertNotIn(".block {", css)

    def test_contraste_titres_passeport(self):
        css = (RACINE / "static" / "css" / "mizane.css").read_text(
            encoding="utf-8"
        )
        self.assertIn(".page-hero.passport-vert h1", css)
        self.assertIn(".page-hero.passport-violet h1", css)
        self.assertIn("color:#0f172a", css.replace(" ", ""))
