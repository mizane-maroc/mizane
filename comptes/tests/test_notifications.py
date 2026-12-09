"""Page Notifications : liste des notifications de l'utilisateur
connecte, plus recentes d'abord, etat vide avec lien cockpit.

Cause du defaut 6 (9 decembre 2026) : /comptes/notifications/
renvoyait 404, aucune route n'existait, alors que le modele
journal.Notification existe. Aucune fausse notification n'est
creee : la page ne fait que lister ce qui est deja en base.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from comptes.models import Citoyen
from journal.models import Notification

Utilisateur = get_user_model()


def creer_utilisateur(email, role):
    utilisateur = Utilisateur.objects.create_user(
        email=email, password="MotDePasseTest123!", role=role
    )
    return utilisateur


class NotificationsTests(TestCase):
    def setUp(self):
        self.citoyen_user = creer_utilisateur(
            "citoyen.notif@example.com", "citoyen"
        )
        Citoyen.objects.create(
            utilisateur=self.citoyen_user,
            nom_complet="Citoyen Notif",
            ville="Casablanca",
        )
        self.avocat_user = creer_utilisateur(
            "avocat.notif@example.com", "avocat"
        )
        self.url = reverse("comptes:page_notifications")

    def test_page_200_pour_utilisateur_connecte(self):
        self.client.force_login(self.citoyen_user)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Notifications")

    def test_anonyme_redirige_vers_connexion(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/se-connecter/", reponse["Location"])
        self.assertIn("next=/comptes/notifications/", reponse["Location"])

    def test_liste_correcte_plus_recentes_d_abord(self):
        ancienne = Notification.objects.create(
            utilisateur=self.citoyen_user,
            type_notification=Notification.TYPE_DELAI,
            contenu="Ancienne alerte delai.",
        )
        recente = Notification.objects.create(
            utilisateur=self.citoyen_user,
            type_notification=Notification.TYPE_NOUVEAU_DOSSIER_F8,
            contenu="Nouveau dossier F8 recu.",
        )
        Notification.objects.create(
            utilisateur=self.avocat_user,
            type_notification=Notification.TYPE_MAJ_BO,
            contenu="Mise a jour BO pour un autre utilisateur.",
        )
        self.client.force_login(self.citoyen_user)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Nouveau dossier F8 recu.")
        self.assertContains(reponse, "Ancienne alerte delai.")
        self.assertContains(reponse, "Nouveau dossier F8")
        self.assertContains(reponse, "Delai")
        self.assertNotContains(
            reponse, "Mise a jour BO pour un autre utilisateur."
        )
        corps = reponse.content.decode("utf-8")
        self.assertLess(
            corps.index("Nouveau dossier F8 recu."),
            corps.index("Ancienne alerte delai."),
        )
        self.assertEqual(
            [n.pk for n in reponse.context["notifications"]],
            [recente.pk, ancienne.pk],
        )

    def test_etat_vide_citoyen_avec_lien_espace(self):
        self.client.force_login(self.citoyen_user)
        reponse = self.client.get(self.url)
        self.assertContains(
            reponse,
            "Aucune notification pour le moment. Les alertes de tes "
            "dossiers sont dans ton cockpit.",
        )
        self.assertContains(
            reponse, reverse("comptes:page_profil")
        )

    def test_etat_vide_avocat_avec_lien_cockpit(self):
        self.client.force_login(self.avocat_user)
        reponse = self.client.get(self.url)
        self.assertContains(
            reponse,
            "Aucune notification pour le moment. Les alertes de tes "
            "dossiers sont dans ton cockpit.",
        )
        self.assertContains(
            reponse, reverse("dossiers:page_cockpit_avocat_f3")
        )

    def test_lien_notifications_dans_mon_compte(self):
        self.client.force_login(self.citoyen_user)
        reponse = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, self.url)
