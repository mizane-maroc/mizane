"""Tests de securite, decisions Lot 1 n. 7, 8 et 9 tranchees le
18 novembre 2026 : 2FA TOTP, verrouillage apres 5 echecs, durees
de session par role, lien de reinitialisation 24h, jetons API.

Toutes les donnees sont des donnees de test, sans contenu
juridique.
"""
import io
import json

from django.conf import settings
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from comptes.models import Avocat, Citoyen, JetonAPI, Utilisateur
from comptes.totp import (
    chiffrer_secret,
    dechiffrer_secret,
    generer_code,
    generer_secret,
    verifier_code,
)
from comptes.views import DUREE_SESSION_PAR_ROLE

MOT_DE_PASSE = "MotDePasseSolide2026!"
URL_CONNEXION = reverse("comptes:connexion")
URL_CONFIGURER = reverse(
    "comptes:double_authentification_configurer"
)
URL_VERIFIER = reverse("comptes:double_authentification_verifier")


def _poster_json(client, url, donnees, **kwargs):
    return client.post(
        url,
        data=json.dumps(donnees),
        content_type="application/json",
        **kwargs,
    )


def _creer_utilisateur(email, mot_de_passe, role, **champs):
    utilisateur = Utilisateur(email=email, role=role, **champs)
    utilisateur.set_password(mot_de_passe)
    utilisateur.save()
    return utilisateur


def _creer_citoyen(email="citoyen@exemple.ma"):
    utilisateur = _creer_utilisateur(email, MOT_DE_PASSE, "citoyen")
    Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Citoyen Test")
    return utilisateur


def _creer_avocat(email, palier=1):
    utilisateur = _creer_utilisateur(email, MOT_DE_PASSE, "avocat")
    Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
    )
    return utilisateur


def _code_actuel(utilisateur):
    """Code TOTP valable maintenant pour le secret de l'utilisateur."""
    utilisateur.refresh_from_db()
    return generer_code(utilisateur.secret_totp())


class TestsTotp(TestCase):
    def test_code_valable_et_code_faux(self):
        secret = generer_secret()
        code = generer_code(secret, moment=1_700_000_000)
        self.assertTrue(verifier_code(secret, code, moment=1_700_000_000))
        self.assertFalse(verifier_code(secret, "000000", moment=1_700_000_000))
        self.assertFalse(verifier_code(secret, "abc", moment=1_700_000_000))

    def test_fenetre_un_pas_voisin_acceptee(self):
        secret = generer_secret()
        code = generer_code(secret, moment=1_700_000_000)
        self.assertTrue(
            verifier_code(secret, code, moment=1_700_000_030)
        )

    def test_secret_chiffre_jamais_en_clair_en_base(self):
        secret = generer_secret()
        chiffre = chiffrer_secret(secret)
        self.assertNotEqual(chiffre, secret)
        self.assertNotIn(secret, chiffre)
        self.assertEqual(dechiffrer_secret(chiffre), secret)
        self.assertIsNone(dechiffrer_secret("format-invalide"))


@override_settings(MIZANE_ACCES_OUVERT=False)
class TestsDoubleAuthentification(TestCase):
    def test_avocat_palier_2_connexion_bloquee_sans_2fa(self):
        _creer_avocat("p2@exemple.ma", palier=2)
        reponse = _poster_json(
            Client(),
            URL_CONNEXION,
            {"identifiant": "p2@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 202)
        self.assertTrue(
            reponse.json()["double_authentification_requise"]
        )
        self.assertTrue(reponse.json()["configuration_requise"])

    def test_admin_connexion_bloquee_sans_2fa(self):
        _creer_utilisateur("admin@exemple.ma", MOT_DE_PASSE, "admin")
        reponse = _poster_json(
            Client(),
            URL_CONNEXION,
            {"identifiant": "admin@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 202)
        self.assertTrue(reponse.json()["configuration_requise"])

    def test_avocat_palier_1_sans_2fa_connexion_directe(self):
        _creer_avocat("p1@exemple.ma", palier=1)
        reponse = _poster_json(
            Client(),
            URL_CONNEXION,
            {"identifiant": "p1@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 200)

    def test_citoyen_sans_2fa_connexion_directe(self):
        _creer_citoyen()
        reponse = _poster_json(
            Client(),
            URL_CONNEXION,
            {"identifiant": "citoyen@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(
            reponse.json()["utilisateur"][
                "double_authentification_obligatoire"
            ]
        )

    def test_parcours_activation_forcee_avocat_palier_2(self):
        _creer_avocat("p2@exemple.ma", palier=2)
        client = Client()
        reponse = _poster_json(
            client,
            URL_CONNEXION,
            {"identifiant": "p2@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 202)
        # La connexion n'est pas terminee : le profil est refuse.
        self.assertEqual(
            client.get(reverse("comptes:profil")).status_code, 401
        )
        # Page de configuration : QR code et code manuel formate,
        # jamais l'URI otpauth brute (lot 1, 2026-12-07).
        page = client.get(URL_CONFIGURER)
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, "otpauth://totp/")
        self.assertContains(page, "data:image/png;base64,")
        self.assertContains(page, "Code manuel")
        # Code faux refuse, code bon active et connecte.
        reponse = _poster_json(client, URL_CONFIGURER, {"code": "000000"})
        self.assertEqual(reponse.status_code, 400)
        reponse = _poster_json(
            client,
            URL_CONFIGURER,
            {"code": _code_actuel(Utilisateur.objects.get(email="p2@exemple.ma"))},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(
            reponse.json()["utilisateur"][
                "double_authentification_activee"
            ]
        )
        self.assertEqual(
            client.get(reverse("comptes:profil")).status_code, 200
        )

    def test_citoyen_2fa_optionnelle_activation_puis_code_a_la_connexion(self):
        utilisateur = _creer_citoyen()
        client = Client()
        client.login(username="citoyen@exemple.ma", password=MOT_DE_PASSE)
        page = client.get(URL_CONFIGURER)
        self.assertEqual(page.status_code, 200)
        reponse = _poster_json(
            client, URL_CONFIGURER, {"code": _code_actuel(utilisateur)}
        )
        self.assertEqual(reponse.status_code, 200)
        utilisateur.refresh_from_db()
        self.assertTrue(utilisateur.double_auth_configuree)
        # Nouvelle connexion : code demande, faux refuse, bon accepte.
        client2 = Client()
        reponse = _poster_json(
            client2,
            URL_CONNEXION,
            {"identifiant": "citoyen@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 202)
        self.assertFalse(reponse.json()["configuration_requise"])
        reponse = _poster_json(client2, URL_VERIFIER, {"code": "000000"})
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(
            client2.get(reverse("comptes:profil")).status_code, 401
        )
        reponse = _poster_json(
            client2, URL_VERIFIER, {"code": _code_actuel(utilisateur)}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            client2.get(reverse("comptes:profil")).status_code, 200
        )

    def test_verifier_sans_attente_401(self):
        reponse = _poster_json(Client(), URL_VERIFIER, {"code": "123456"})
        self.assertEqual(reponse.status_code, 401)


class TestsVerrouillageEtSessions(TestCase):
    def test_5_echecs_bloquent_30_minutes(self):
        _creer_citoyen()
        client = Client()
        for numero in range(4):
            reponse = _poster_json(
                client,
                URL_CONNEXION,
                {
                    "identifiant": "citoyen@exemple.ma",
                    "mot_de_passe": "MauvaisMotDePasse2026!",
                },
            )
            self.assertEqual(reponse.status_code, 401, numero)
        reponse = _poster_json(
            client,
            URL_CONNEXION,
            {
                "identifiant": "citoyen@exemple.ma",
                "mot_de_passe": "MauvaisMotDePasse2026!",
            },
        )
        self.assertEqual(reponse.status_code, 429)
        self.assertIn("bloque", reponse.json()["detail"])
        self.assertIn("30", reponse.json()["detail"])
        utilisateur = Utilisateur.objects.get(email="citoyen@exemple.ma")
        self.assertEqual(utilisateur.echecs_connexion, 5)
        self.assertIsNotNone(utilisateur.bloque_jusqu_a)
        # Meme le bon mot de passe est refuse tant que ca dure.
        reponse = _poster_json(
            client,
            URL_CONNEXION,
            {"identifiant": "citoyen@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 429)

    def test_identifiant_inconnu_message_generique(self):
        reponse = _poster_json(
            Client(),
            URL_CONNEXION,
            {"identifiant": "inconnu@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 401)
        self.assertIn("incorrect", reponse.json()["detail"])
        self.assertNotIn("bloque", reponse.json()["detail"])

    def test_connexion_reussie_remet_le_compteur_a_zero(self):
        _creer_citoyen()
        client = Client()
        for _ in range(2):
            _poster_json(
                client,
                URL_CONNEXION,
                {
                    "identifiant": "citoyen@exemple.ma",
                    "mot_de_passe": "MauvaisMotDePasse2026!",
                },
            )
        reponse = _poster_json(
            client,
            URL_CONNEXION,
            {"identifiant": "citoyen@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 200)
        utilisateur = Utilisateur.objects.get(email="citoyen@exemple.ma")
        self.assertEqual(utilisateur.echecs_connexion, 0)
        self.assertIsNone(utilisateur.bloque_jusqu_a)

    def test_durees_de_session_par_role(self):
        cas = [
            ("citoyen", _creer_citoyen, 14 * 24 * 3600),
            ("avocat", lambda: _creer_avocat("av@exemple.ma", 1), 7 * 24 * 3600),
        ]
        for role, creer, duree_attendue in cas:
            with self.subTest(role=role):
                utilisateur = creer()
                client = Client()
                reponse = _poster_json(
                    client,
                    URL_CONNEXION,
                    {
                        "identifiant": utilisateur.email,
                        "mot_de_passe": MOT_DE_PASSE,
                    },
                )
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(
                    DUREE_SESSION_PAR_ROLE[role], duree_attendue
                )
                age = client.session.get_expiry_age()
                self.assertAlmostEqual(age, duree_attendue, delta=120)

    def test_duree_de_session_admin_8_heures(self):
        # L'admin passe par l'activation 2FA obligatoire avant
        # que la session (8 heures) soit creee.
        _creer_utilisateur("ad@exemple.ma", MOT_DE_PASSE, "admin")
        client = Client()
        reponse = _poster_json(
            client,
            URL_CONNEXION,
            {"identifiant": "ad@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 202)
        page = client.get(URL_CONFIGURER)
        self.assertEqual(page.status_code, 200)
        utilisateur = Utilisateur.objects.get(email="ad@exemple.ma")
        reponse = _poster_json(
            client, URL_CONFIGURER, {"code": _code_actuel(utilisateur)}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(DUREE_SESSION_PAR_ROLE["admin"], 8 * 3600)
        age = client.session.get_expiry_age()
        self.assertAlmostEqual(age, 8 * 3600, delta=120)

    def test_lien_reinitialisation_valable_24h(self):
        self.assertEqual(settings.PASSWORD_RESET_TIMEOUT, 86400)


class TestsJetonAPI(TestCase):
    def setUp(self):
        self.utilisateur = _creer_citoyen()
        self.jeton, self.cle = JetonAPI.emettre(
            self.utilisateur, nom="Application de test"
        )

    def test_cle_stockee_hachee_seulement(self):
        self.assertNotEqual(self.jeton.cle_hachee, self.cle)
        self.assertEqual(self.jeton.prefixe, self.cle[:8])
        self.assertEqual(JetonAPI.par_cle(self.cle), self.jeton)
        self.assertIsNone(JetonAPI.par_cle("cle-invalide-de-test"))

    def test_endpoint_sans_jeton_401_avec_jeton_200(self):
        url = reverse("tribunal:api_competence")
        self.assertEqual(
            self.client.get(url, {"nature": "bail"}).status_code, 401
        )
        reponse = self.client.get(
            url,
            {"nature": "bail"},
            HTTP_AUTHORIZATION="Token cle-invalide-de-test",
        )
        self.assertEqual(reponse.status_code, 401)
        reponse = self.client.get(
            url,
            {"nature": "bail"},
            HTTP_AUTHORIZATION=f"Token {self.cle}",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["type_tribunal"], "tpi")
        self.jeton.refresh_from_db()
        self.assertIsNotNone(self.jeton.derniere_utilisation)

    def test_jeton_revoque_refuse(self):
        url = reverse("tribunal:api_competence")
        self.jeton.revoquer()
        reponse = self.client.get(
            url,
            {"nature": "bail"},
            HTTP_AUTHORIZATION=f"Token {self.cle}",
        )
        self.assertEqual(reponse.status_code, 401)

    def test_commande_emettre_revoquer_lister(self):
        sortie = io.StringIO()
        call_command(
            "jeton_api",
            "emettre",
            email="citoyen@exemple.ma",
            nom="Commande de test",
            stdout=sortie,
        )
        lignes = sortie.getvalue().strip().splitlines()
        cle_emise = lignes[-1].strip()
        self.assertIsNotNone(JetonAPI.par_cle(cle_emise))
        sortie = io.StringIO()
        call_command(
            "jeton_api", "lister", email="citoyen@exemple.ma", stdout=sortie
        )
        self.assertIn("citoyen@exemple.ma", sortie.getvalue())
        jeton_emis = JetonAPI.par_cle(cle_emise)
        call_command(
            "jeton_api",
            "revoquer",
            jeton_id=jeton_emis.id,
            stdout=io.StringIO(),
        )
        self.assertIsNone(JetonAPI.par_cle(cle_emise))
