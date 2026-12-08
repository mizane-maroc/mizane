"""Tests de la page Securite et de la photo de profil avocat
(lots 5 et 6).

Page Securite : acces, codes de recuperation, revocation de
session, export des donnees, suppression du compte, alertes de
connexion, changement de mot de passe et mot de passe oublie.
Photo de profil : televersement et affichage dans l'annuaire,
avocats seulement.
"""
import json
import re
import shutil
import tempfile
from io import BytesIO

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from comptes.models import (
    AlerteConnexion,
    Avocat,
    Citoyen,
    CodeRecuperation,
    SessionUtilisateur,
    Utilisateur,
)
from comptes.totp import generer_code, generer_secret

MOT_DE_PASSE = "MotDePasseSolide2026!"
NOUVEAU_MOT_DE_PASSE = "AutreMotDePasseSolide2026!"
URL_SECURITE = reverse("comptes:page_securite")
URL_CONNEXION = reverse("comptes:connexion")
URL_VERIFIER = reverse("comptes:double_authentification_verifier")


def _creer_utilisateur(email, mot_de_passe, role, **champs):
    utilisateur = Utilisateur(email=email, role=role, **champs)
    utilisateur.set_password(mot_de_passe)
    utilisateur.save()
    return utilisateur


def _creer_citoyen(email="citoyen@exemple.ma"):
    utilisateur = _creer_utilisateur(email, MOT_DE_PASSE, "citoyen")
    Citoyen.objects.create(
        utilisateur=utilisateur, nom_complet="Citoyen Test"
    )
    return utilisateur


def _creer_avocat(email="avocat@exemple.ma", palier=1):
    utilisateur = _creer_utilisateur(email, MOT_DE_PASSE, "avocat")
    avocat = Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
        justificatif_barreau_verifie=True,
    )
    return utilisateur, avocat


def _poster_json(client, url, donnees, **kwargs):
    return client.post(
        url,
        data=json.dumps(donnees),
        content_type="application/json",
        **kwargs,
    )


def _image_png():
    """Petite image PNG valable, pour le televersement."""
    from PIL import Image

    tampon = BytesIO()
    Image.new("RGB", (10, 10), color="red").save(tampon, format="PNG")
    return tampon.getvalue()


class TestsPageSecurite(TestCase):
    def test_page_securite_redirige_si_anonyme(self):
        reponse = self.client.get(URL_SECURITE)
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/se-connecter/", reponse["Location"])

    def test_page_securite_accessible_connecte(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_SECURITE)
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        for attendu in (
            "Double authentification",
            "Codes de récupération",
            "Sessions actives",
            "Alertes de connexion",
            "Mes données",
            "Supprimer mon compte",
            "double-authentification/configurer/",
        ):
            self.assertIn(attendu, contenu)

    def test_page_securite_sans_photo_pour_citoyen(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_SECURITE)
        self.assertNotIn(
            "Photo de profil", reponse.content.decode("utf-8")
        )

    def test_page_securite_avec_photo_pour_avocat(self):
        utilisateur, _avocat = _creer_avocat()
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_SECURITE)
        self.assertIn(
            "Photo de profil", reponse.content.decode("utf-8")
        )

    def test_page_securite_dit_pourquoi_le_courriel_n_est_pas_envoye(self):
        # Defaut 8 (test avocat live 2026-12-08) : les alertes
        # indiquaient "Courriel non envoyé" sans dire pourquoi.
        # Diagnostic : en production, l'envoi SMTP n'est actif
        # que si EMAIL_HOST est renseigne (settings_prod) ; sinon
        # aucun courriel n'est envoye et l'alerte reste dans la
        # page. La page le dit desormais clairement, sans simuler
        # un envoi.
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        reponse = self.client.get(URL_SECURITE)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            "aucun serveur d'envoi n'est configuré sur le serveur",
        )
        self.assertContains(reponse, "Aucun courriel d'alerte n'est envoyé")

    def test_page_securite_sans_bandeau_quand_smtp_configure(self):
        from django.test import override_settings

        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="smtp.exemple.ma",
        ):
            reponse = self.client.get(URL_SECURITE)
            self.assertEqual(reponse.status_code, 200)
            self.assertNotContains(
                reponse,
                "aucun serveur d'envoi n'est configuré sur le serveur",
            )


class TestsCodesRecuperation(TestCase):
    def test_generation_dix_codes_affiches_une_seule_fois(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("comptes:generer_codes_recuperation"),
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            CodeRecuperation.objects.filter(
                utilisateur=utilisateur, utilise=False
            ).count(),
            10,
        )
        codes = re.findall(
            r"[A-Z2-9]{4}-[A-Z2-9]{4}",
            reponse.content.decode("utf-8"),
        )
        self.assertEqual(len(codes), 10)
        reponse2 = self.client.get(URL_SECURITE)
        contenu2 = reponse2.content.decode("utf-8")
        for code in codes:
            self.assertNotIn(code, contenu2)

    def test_nouvelle_generation_annule_anciens_codes(self):
        utilisateur = _creer_citoyen()
        anciens = CodeRecuperation.generer_pour(utilisateur)
        self.client.force_login(utilisateur)
        self.client.post(
            reverse("comptes:generer_codes_recuperation")
        )
        self.assertFalse(
            CodeRecuperation.verifier(anciens[0], utilisateur)
        )
        self.assertEqual(
            CodeRecuperation.objects.filter(
                utilisateur=utilisateur, utilise=False
            ).count(),
            10,
        )

    def test_code_recuperation_permet_connexion_2fa(self):
        utilisateur = _creer_citoyen()
        utilisateur.definir_secret_totp(generer_secret())
        utilisateur.double_auth_activee = True
        utilisateur.save()
        codes = CodeRecuperation.generer_pour(utilisateur)
        reponse = _poster_json(
            self.client,
            URL_CONNEXION,
            {"identifiant": utilisateur.email, "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 202)
        reponse = _poster_json(
            self.client, URL_VERIFIER, {"code": codes[0]}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(
            CodeRecuperation.objects.filter(
                utilisateur=utilisateur, utilise=True
            ).exists()
        )
        # Le meme code ne sert pas deux fois.
        self.client.logout()
        _poster_json(
            self.client,
            URL_CONNEXION,
            {"identifiant": utilisateur.email, "mot_de_passe": MOT_DE_PASSE},
        )
        reponse = _poster_json(
            self.client, URL_VERIFIER, {"code": codes[0]}
        )
        self.assertEqual(reponse.status_code, 400)

    def test_code_totp_toujours_valable_apres_codes(self):
        utilisateur = _creer_citoyen()
        secret = generer_secret()
        utilisateur.definir_secret_totp(secret)
        utilisateur.double_auth_activee = True
        utilisateur.save()
        CodeRecuperation.generer_pour(utilisateur)
        _poster_json(
            self.client,
            URL_CONNEXION,
            {"identifiant": utilisateur.email, "mot_de_passe": MOT_DE_PASSE},
        )
        reponse = _poster_json(
            self.client,
            URL_VERIFIER,
            {"code": generer_code(secret)},
        )
        self.assertEqual(reponse.status_code, 200)


class TestsSessionsEtAlertes(TestCase):
    def test_revocation_session_autre_appareil(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        autre = SessionUtilisateur.objects.create(
            utilisateur=utilisateur,
            cle_session="fausse-cle-session-123",
            appareil="Autre appareil",
            date_expiration=timezone.now() + timezone.timedelta(days=1),
            active=True,
        )
        reponse = self.client.post(
            reverse("comptes:revoquer_session"),
            {"session_id": str(autre.pk)},
        )
        self.assertEqual(reponse.status_code, 302)
        autre.refresh_from_db()
        self.assertFalse(autre.active)

    def test_revocation_session_courante_refusee(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        # force_login declenche le signal : la session courante
        # est deja suivie en base.
        courante = SessionUtilisateur.objects.get(
            utilisateur=utilisateur,
            cle_session=self.client.session.session_key,
            active=True,
        )
        reponse = self.client.post(
            reverse("comptes:revoquer_session"),
            {"session_id": str(courante.pk)},
        )
        self.assertEqual(reponse.status_code, 302)
        courante.refresh_from_db()
        self.assertTrue(courante.active)

    def test_alerte_connexion_nouvel_appareil_puis_connue(self):
        utilisateur = _creer_citoyen()
        donnees = {
            "identifiant": utilisateur.email,
            "mot_de_passe": MOT_DE_PASSE,
        }
        reponse = _poster_json(
            self.client,
            URL_CONNEXION,
            donnees,
            HTTP_USER_AGENT="Navigateur Test 1",
            REMOTE_ADDR="192.0.2.10",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            AlerteConnexion.objects.filter(
                utilisateur=utilisateur
            ).count(),
            1,
        )
        alerte = AlerteConnexion.objects.get(utilisateur=utilisateur)
        self.assertTrue(alerte.nouvel_appareil)
        self.assertFalse(alerte.courriel_envoye)
        self.client.logout()
        reponse = _poster_json(
            self.client,
            URL_CONNEXION,
            donnees,
            HTTP_USER_AGENT="Navigateur Test 1",
            REMOTE_ADDR="192.0.2.10",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            AlerteConnexion.objects.filter(
                utilisateur=utilisateur
            ).count(),
            1,
        )
        self.client.logout()
        reponse = _poster_json(
            self.client,
            URL_CONNEXION,
            donnees,
            HTTP_USER_AGENT="Navigateur Test 2",
            REMOTE_ADDR="192.0.2.10",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            AlerteConnexion.objects.filter(
                utilisateur=utilisateur
            ).count(),
            2,
        )


class TestsExportEtSuppression(TestCase):
    def test_export_donnees_contient_email(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        reponse = self.client.get(
            reverse("comptes:telecharger_donnees")
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(
            "attachment", reponse["Content-Disposition"]
        )
        donnees = json.loads(reponse.content.decode("utf-8"))
        self.assertEqual(donnees["compte"]["email"], utilisateur.email)
        self.assertEqual(donnees["compte"]["role"], "citoyen")
        self.assertEqual(
            donnees["profil"]["nom_complet"], "Citoyen Test"
        )
        self.assertNotIn("mot_de_passe", donnees["compte"])
        self.assertNotIn("secret_totp", json.dumps(donnees))

    def test_export_donnees_redirige_si_anonyme(self):
        reponse = self.client.get(
            reverse("comptes:telecharger_donnees")
        )
        self.assertEqual(reponse.status_code, 302)

    def test_suppression_demandee_anonymise_compte(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("comptes:supprimer_mon_compte"),
            {"confirmation": "oui"},
        )
        self.assertEqual(reponse.status_code, 302)
        utilisateur.refresh_from_db()
        self.assertFalse(utilisateur.is_active)
        self.assertTrue(
            utilisateur.email.startswith("compte_supprime_")
        )

    def test_suppression_sans_confirmation_refusee(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("comptes:supprimer_mon_compte"), {}
        )
        self.assertEqual(reponse.status_code, 302)
        utilisateur.refresh_from_db()
        self.assertTrue(utilisateur.is_active)
        self.assertEqual(utilisateur.email, "citoyen@exemple.ma")


class TestsMotDePasse(TestCase):
    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_mot_de_passe_oublie_flux_complet(self):
        utilisateur = _creer_citoyen()
        reponse = self.client.post(
            reverse("comptes:mot_de_passe_oublie"),
            {"email": utilisateur.email},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [utilisateur.email])
        trouve = re.search(
            r"/comptes/reinitialiser/(\S+)/(\S+)/",
            mail.outbox[0].body,
        )
        self.assertIsNotNone(trouve)
        lien = (
            reverse(
                "comptes:reinitialisation_confirmer",
                kwargs={
                    "uidb64": trouve.group(1),
                    "token": trouve.group(2),
                },
            )
        )
        reponse = self.client.get(lien, follow=True)
        self.assertEqual(reponse.status_code, 200)
        reponse = self.client.post(
            reponse.redirect_chain[-1][0]
            if reponse.redirect_chain
            else lien,
            {
                "new_password1": NOUVEAU_MOT_DE_PASSE,
                "new_password2": NOUVEAU_MOT_DE_PASSE,
            },
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(
            self.client.login(
                username=utilisateur.email,
                password=NOUVEAU_MOT_DE_PASSE,
            )
        )

    def test_changement_mot_de_passe(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("comptes:mot_de_passe_changer"),
            {
                "old_password": MOT_DE_PASSE,
                "new_password1": NOUVEAU_MOT_DE_PASSE,
                "new_password2": NOUVEAU_MOT_DE_PASSE,
            },
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/securite/", reponse["Location"])
        self.client.logout()
        self.assertTrue(
            self.client.login(
                username=utilisateur.email,
                password=NOUVEAU_MOT_DE_PASSE,
            )
        )


class TestsPhotoAvocat(TestCase):
    def setUp(self):
        self.media_temp = tempfile.mkdtemp()
        self.surcharge = override_settings(MEDIA_ROOT=self.media_temp)
        self.surcharge.enable()

    def tearDown(self):
        self.surcharge.disable()
        shutil.rmtree(self.media_temp, ignore_errors=True)

    def test_televersement_photo_avocat_et_annuaire(self):
        utilisateur, avocat = _creer_avocat()
        self.client.force_login(utilisateur)
        fichier = SimpleUploadedFile(
            "photo.png", _image_png(), content_type="image/png"
        )
        reponse = self.client.post(
            reverse("comptes:televerser_photo"),
            {"photo": fichier},
        )
        self.assertEqual(reponse.status_code, 302)
        avocat.refresh_from_db()
        self.assertTrue(bool(avocat.photo))
        self.assertIn("avocats/photos/", avocat.photo.name)
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(
            avocat.photo.url, reponse.content.decode("utf-8")
        )

    def test_televersement_photo_refuse_pour_citoyen(self):
        utilisateur = _creer_citoyen()
        self.client.force_login(utilisateur)
        fichier = SimpleUploadedFile(
            "photo.png", _image_png(), content_type="image/png"
        )
        reponse = self.client.post(
            reverse("comptes:televerser_photo"),
            {"photo": fichier},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertFalse(Avocat.objects.exists())

    def test_retrait_photo_avocat(self):
        utilisateur, avocat = _creer_avocat()
        self.client.force_login(utilisateur)
        fichier = SimpleUploadedFile(
            "photo.png", _image_png(), content_type="image/png"
        )
        self.client.post(
            reverse("comptes:televerser_photo"),
            {"photo": fichier},
        )
        avocat.refresh_from_db()
        self.assertTrue(bool(avocat.photo))
        reponse = self.client.post(
            reverse("comptes:televerser_photo"),
            {"retirer_photo": "oui"},
        )
        self.assertEqual(reponse.status_code, 302)
        avocat.refresh_from_db()
        self.assertFalse(bool(avocat.photo))


class TestsPageCodeDoubleAuth(TestCase):
    """Page HTML de saisie du code 2FA : sans elle, un compte avec
    2FA ne pouvait pas se connecter depuis le navigateur."""

    def _citoyen_2fa(self):
        utilisateur = _creer_citoyen()
        secret = generer_secret()
        utilisateur.definir_secret_totp(secret)
        utilisateur.double_auth_activee = True
        utilisateur.save()
        return utilisateur, secret

    def test_mot_de_passe_puis_code_totp_connecte(self):
        utilisateur, secret = self._citoyen_2fa()
        reponse = self.client.post(
            reverse("comptes:page_connexion"),
            {"identifiant": utilisateur.email, "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/double-authentification/code/", reponse.url)
        reponse = self.client.get(reponse.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("Code de sécurité", reponse.content.decode("utf-8"))
        reponse = self.client.post(
            reverse("comptes:double_authentification_code"),
            {"code": "000000"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("Code incorrect", reponse.content.decode("utf-8"))
        reponse = self.client.post(
            reverse("comptes:double_authentification_code"),
            {"code": generer_code(secret)},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/mon-compte/", reponse.url)
        reponse = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("Citoyen Test", reponse.content.decode("utf-8"))

    def test_code_recuperation_depuis_la_page(self):
        utilisateur, _secret = self._citoyen_2fa()
        codes = CodeRecuperation.generer_pour(utilisateur)
        self.client.post(
            reverse("comptes:page_connexion"),
            {"identifiant": utilisateur.email, "mot_de_passe": MOT_DE_PASSE},
        )
        reponse = self.client.post(
            reverse("comptes:double_authentification_code"),
            {"code": codes[0]},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(
            CodeRecuperation.objects.filter(
                utilisateur=utilisateur, utilise=True
            ).exists()
        )
