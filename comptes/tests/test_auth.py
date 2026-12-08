"""Tests d'authentification (lot 1, agent AUTH).

Inscription citoyen et avocat, connexion par courriel et par
telephone, echecs de connexion, deconnexion totale, refus d'acces
par role et par palier, et utilitaire peut_recevoir_f8.
"""
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse

from comptes.models import Avocat, Citoyen, SessionUtilisateur
from comptes.permissions import (
    acces_f8_requis,
    palier_minimum_requis,
    peut_recevoir_f8,
    role_requis,
)
from comptes.views import serialiser_utilisateur

Utilisateur = get_user_model()

MOT_DE_PASSE = "MotDePasseSolide2026!"


def _creer_utilisateur(email, mot_de_passe, role, **champs):
    """Cree un utilisateur avec mot de passe hache. Le manager par
    defaut de Django exige un argument username, retire du modele
    Mizane : on passe donc par set_password directement."""
    utilisateur = Utilisateur(email=email, role=role, **champs)
    utilisateur.set_password(mot_de_passe)
    utilisateur.save()
    return utilisateur


def _creer_citoyen(email="citoyen@exemple.ma", mot_de_passe=MOT_DE_PASSE):
    utilisateur = _creer_utilisateur(email, mot_de_passe, "citoyen")
    Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Citoyen Test")
    return utilisateur


def _creer_avocat(
    email="avocat@exemple.ma",
    mot_de_passe=MOT_DE_PASSE,
    palier=1,
):
    utilisateur = _creer_utilisateur(email, mot_de_passe, "avocat")
    Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
    )
    return utilisateur


def _poster_json(client, url, donnees):
    return client.post(
        url, data=json.dumps(donnees), content_type="application/json"
    )


class TestsInscription(TestCase):
    def setUp(self):
        self.client = Client()
        self.url = reverse("comptes:inscription")

    def test_inscription_citoyen(self):
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "email": "nouveau@exemple.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "role": "citoyen",
                "nom_complet": "Nouveau Citoyen",
                "ville": "Rabat",
                "est_mre": True,
            },
        )
        self.assertEqual(reponse.status_code, 201)
        donnees = reponse.json()["utilisateur"]
        self.assertEqual(donnees["email"], "nouveau@exemple.ma")
        self.assertEqual(donnees["role"], "citoyen")
        self.assertEqual(donnees["profil"]["nom_complet"], "Nouveau Citoyen")
        self.assertTrue(donnees["profil"]["est_mre"])
        self.assertNotIn("password", reponse.json())
        self.assertNotIn("mot_de_passe", reponse.json())
        utilisateur = Utilisateur.objects.get(email="nouveau@exemple.ma")
        self.assertTrue(utilisateur.check_password(MOT_DE_PASSE))
        self.assertNotEqual(utilisateur.password, MOT_DE_PASSE)
        self.assertTrue(
            Citoyen.objects.filter(utilisateur=utilisateur).exists()
        )

    def test_inscription_avocat_palier_1_par_defaut(self):
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "email": "avocat-nouveau@exemple.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "role": "avocat",
                "nom_complet": "Nouvel Avocat",
                "ville": "Casablanca",
                "barreau": "Casablanca",
                "specialites": ["famille", "travail"],
            },
        )
        self.assertEqual(reponse.status_code, 201)
        donnees = reponse.json()["utilisateur"]
        self.assertEqual(donnees["role"], "avocat")
        self.assertEqual(donnees["profil"]["palier"], 1)
        self.assertEqual(
            sorted(donnees["profil"]["specialites"]),
            ["famille", "travail"],
        )
        utilisateur = Utilisateur.objects.get(
            email="avocat-nouveau@exemple.ma"
        )
        self.assertTrue(
            Avocat.objects.filter(utilisateur=utilisateur).exists()
        )

    def test_inscription_nom_en_liste_nettoye(self):
        """Un nom recu comme liste (par exemple ["hamza "]) est
        nettoye au lieu d'etre stocke ou affiche avec crochets."""
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "email": "nom-liste@exemple.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "role": "avocat",
                "nom_complet": ["hamza "],
                "ville": "Casablanca",
                "barreau": "Casablanca",
            },
        )
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(
            reponse.json()["utilisateur"]["profil"]["nom_complet"],
            "hamza",
        )
        utilisateur = Utilisateur.objects.get(email="nom-liste@exemple.ma")
        self.assertEqual(utilisateur.profil_avocat.nom_complet, "hamza")

    def test_inscription_nom_representation_liste_nettoye(self):
        """Un nom recu comme representation de liste ("['hamza ']")
        est nettoye avant stockage."""
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "email": "nom-repr@exemple.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "role": "citoyen",
                "nom_complet": "['hamza ']",
                "ville": "Rabat",
            },
        )
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(
            reponse.json()["utilisateur"]["profil"]["nom_complet"],
            "hamza",
        )
        utilisateur = Utilisateur.objects.get(email="nom-repr@exemple.ma")
        self.assertEqual(utilisateur.profil_citoyen.nom_complet, "hamza")

    def test_serialiseur_nom_corrompu_en_base_affiche_propre(self):
        """Une ligne deja corrompue en base ("['hamza ']") s'affiche
        proprement, sans toucher a la base."""
        utilisateur = _creer_avocat(email="nom-sale@exemple.ma")
        Avocat.objects.filter(utilisateur=utilisateur).update(
            nom_complet="['hamza ']"
        )
        utilisateur = Utilisateur.objects.get(pk=utilisateur.pk)
        donnees = serialiser_utilisateur(utilisateur)
        self.assertEqual(donnees["profil"]["nom_complet"], "hamza")

    def test_page_profil_nom_corrompu_affiche_propre(self):
        utilisateur = _creer_avocat(email="nom-sale-page@exemple.ma")
        Avocat.objects.filter(utilisateur=utilisateur).update(
            nom_complet="['hamza ']"
        )
        self.client.force_login(utilisateur)
        reponse = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "hamza")
        self.assertNotContains(reponse, "['hamza ']")

    def test_inscription_admin_refusee(self):
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "email": "admin@exemple.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "role": "admin",
                "nom_complet": "Faux Admin",
            },
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertFalse(
            Utilisateur.objects.filter(email="admin@exemple.ma").exists()
        )

    def test_inscription_mot_de_passe_trop_court_refusee(self):
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "email": "faible@exemple.ma",
                "mot_de_passe": "court",
                "role": "citoyen",
                "nom_complet": "Mot Faible",
            },
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("mot_de_passe", reponse.json()["erreurs"])
        self.assertFalse(
            Utilisateur.objects.filter(email="faible@exemple.ma").exists()
        )

    def test_inscription_email_deja_utilise_refusee(self):
        _creer_citoyen(email="deja@exemple.ma")
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "email": "deja@exemple.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "role": "citoyen",
                "nom_complet": "Doublon",
            },
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("email", reponse.json()["erreurs"])

    def test_inscription_avocat_sans_barreau_refusee(self):
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "email": "sans-barreau@exemple.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "role": "avocat",
                "nom_complet": "Sans Barreau",
                "ville": "Fes",
            },
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("barreau", reponse.json()["erreurs"])


class TestsConnexion(TestCase):
    def setUp(self):
        self.client = Client()
        self.url = reverse("comptes:connexion")

    def test_connexion_par_courriel(self):
        _creer_citoyen()
        reponse = _poster_json(
            self.client,
            self.url,
            {"identifiant": "citoyen@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse.json()["utilisateur"]["email"], "citoyen@exemple.ma"
        )
        profil = self.client.get(reverse("comptes:profil"))
        self.assertEqual(profil.status_code, 200)

    def test_connexion_par_telephone(self):
        utilisateur = _creer_utilisateur(
            "tel@exemple.ma",
            MOT_DE_PASSE,
            "citoyen",
            telephone="+212600000001",
        )
        Citoyen.objects.create(
            utilisateur=utilisateur, nom_complet="Par Telephone"
        )
        reponse = _poster_json(
            self.client,
            self.url,
            {"identifiant": "+212600000001", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse.json()["utilisateur"]["email"], "tel@exemple.ma"
        )

    def test_connexion_echouee_mauvais_mot_de_passe(self):
        _creer_citoyen()
        reponse = _poster_json(
            self.client,
            self.url,
            {
                "identifiant": "citoyen@exemple.ma",
                "mot_de_passe": "MauvaisMotDePasse2026!",
            },
        )
        self.assertEqual(reponse.status_code, 401)
        profil = self.client.get(reverse("comptes:profil"))
        self.assertEqual(profil.status_code, 401)

    def test_connexion_echouee_identifiant_inconnu(self):
        reponse = _poster_json(
            self.client,
            self.url,
            {"identifiant": "inconnu@exemple.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 401)


class TestsProfilEtDeconnexion(TestCase):
    def test_profil_sans_connexion_refuse(self):
        reponse = Client().get(reverse("comptes:profil"))
        self.assertEqual(reponse.status_code, 401)

    def test_profil_connecte_renvoie_role_langue_et_profil(self):
        _creer_citoyen()
        client = Client()
        client.login(username="citoyen@exemple.ma", password=MOT_DE_PASSE)
        reponse = client.get(reverse("comptes:profil"))
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()["utilisateur"]
        self.assertEqual(donnees["role"], "citoyen")
        self.assertEqual(donnees["langue_preferee"], "fr")
        self.assertEqual(donnees["profil"]["nom_complet"], "Citoyen Test")

    def test_deconnexion(self):
        _creer_citoyen()
        client = Client()
        client.login(username="citoyen@exemple.ma", password=MOT_DE_PASSE)
        reponse = client.post(reverse("comptes:deconnexion"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            client.get(reverse("comptes:profil")).status_code, 401
        )

    def test_deconnexion_totale_revoque_les_sessions(self):
        utilisateur = _creer_citoyen()
        client_1 = Client()
        client_2 = Client()
        client_1.login(username="citoyen@exemple.ma", password=MOT_DE_PASSE)
        client_2.login(username="citoyen@exemple.ma", password=MOT_DE_PASSE)
        self.assertEqual(
            SessionUtilisateur.objects.filter(
                utilisateur=utilisateur, active=True
            ).count(),
            2,
        )
        reponse = client_1.post(reverse("comptes:deconnexion_totale"))
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(
            SessionUtilisateur.objects.filter(
                utilisateur=utilisateur, active=True
            ).exists()
        )
        self.assertEqual(
            client_1.get(reverse("comptes:profil")).status_code, 401
        )
        # La session du deuxieme appareil est revoquee aussi : le
        # middleware de revocation deconnecte a la requete suivante.
        self.assertEqual(
            client_2.get(reverse("comptes:profil")).status_code, 401
        )

    def test_deconnexion_totale_sans_connexion_refusee(self):
        reponse = Client().post(reverse("comptes:deconnexion_totale"))
        self.assertEqual(reponse.status_code, 401)


@override_settings(MIZANE_ACCES_OUVERT=False)
class TestsPermissions(TestCase):
    def setUp(self):
        self.usine = RequestFactory()

    def _requete_avec(self, utilisateur):
        requete = self.usine.get("/")
        requete.user = utilisateur
        return requete

    def test_acces_refuse_sans_le_bon_role(self):
        citoyen = _creer_citoyen()

        @role_requis("avocat")
        def vue_reservee(request):
            from django.http import JsonResponse

            return JsonResponse({"ok": True})

        self.assertEqual(
            vue_reservee(self._requete_avec(citoyen)).status_code, 403
        )
        avocat = _creer_avocat(email="ok@exemple.ma")
        self.assertEqual(
            vue_reservee(self._requete_avec(avocat)).status_code, 200
        )

    def test_acces_refuse_sans_connexion(self):
        @role_requis("citoyen")
        def vue_reservee(request):
            from django.http import JsonResponse

            return JsonResponse({"ok": True})

        self.assertEqual(
            vue_reservee(self._requete_avec(AnonymousUser())).status_code,
            401,
        )

    def test_palier_minimum_refuse_avocat_palier_1(self):
        palier_1 = _creer_avocat(email="p1@exemple.ma", palier=1)
        palier_2 = _creer_avocat(email="p2@exemple.ma", palier=2)

        @palier_minimum_requis(2)
        def vue_palier_2(request):
            from django.http import JsonResponse

            return JsonResponse({"ok": True})

        self.assertEqual(
            vue_palier_2(self._requete_avec(palier_1)).status_code, 403
        )
        self.assertEqual(
            vue_palier_2(self._requete_avec(palier_2)).status_code, 200
        )

    def test_acces_f8_refuse_palier_1_accepte_palier_3(self):
        palier_1 = _creer_avocat(email="f1@exemple.ma", palier=1)
        palier_3 = _creer_avocat(email="f3@exemple.ma", palier=3)

        @acces_f8_requis
        def vue_f8(request):
            from django.http import JsonResponse

            return JsonResponse({"ok": True})

        self.assertEqual(
            vue_f8(self._requete_avec(palier_1)).status_code, 403
        )
        self.assertEqual(
            vue_f8(self._requete_avec(palier_3)).status_code, 200
        )

    def test_peut_recevoir_f8(self):
        self.assertFalse(peut_recevoir_f8(_creer_citoyen()))
        self.assertFalse(
            peut_recevoir_f8(_creer_avocat(email="a1@exemple.ma", palier=1))
        )
        self.assertTrue(
            peut_recevoir_f8(_creer_avocat(email="a2@exemple.ma", palier=2))
        )
        self.assertTrue(
            peut_recevoir_f8(_creer_avocat(email="a3@exemple.ma", palier=3))
        )
        self.assertFalse(peut_recevoir_f8(AnonymousUser()))
        self.assertFalse(peut_recevoir_f8(None))

    def test_serialiser_ne_renvoie_jamais_le_mot_de_passe(self):
        utilisateur = _creer_citoyen()
        donnees = serialiser_utilisateur(utilisateur)
        self.assertNotIn("password", donnees)
        self.assertNotIn("mot_de_passe", donnees)


class TestsReinitialisationMotDePasse(TestCase):
    def test_page_mot_de_passe_oublie_affichee(self):
        reponse = Client().get(reverse("comptes:mot_de_passe_oublie"))
        self.assertEqual(reponse.status_code, 200)

    def test_demande_pour_courriel_inconnu_ne_revele_rien(self):
        # Meme reponse que pour un courriel existant : pas d'enumeration.
        reponse = Client().post(
            reverse("comptes:mot_de_passe_oublie"),
            {"email": "inconnu@exemple.ma"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(
            reponse.url.endswith("/mot-de-passe-oublie/envoye/")
        )
