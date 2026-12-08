"""Tests des comptes citoyens (Lot 2, agent PARCOURS) : historique,
favoris et abonnement.

Regles : historique et favoris propres a chaque citoyen, jamais
renvoyes a un autre utilisateur ; abonnement citoyen 149 DH par
mois et 1 499 DH par an ; la formule Gratuite est une option
temporaire pour les tests, avant la societe ; aucun paiement code
dans ce lot.
"""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from moteur.models import HistoriqueRecherche, STATUT_REPONSE
from parcours.models import Favori
from parcours.tests.utilitaires import creer_question

Utilisateur = get_user_model()
AVERTISSEMENT = settings.MIZANE_AVERTISSEMENT["fr"]


def _creer_utilisateur(email):
    utilisateur = Utilisateur.objects.create(email=email)
    utilisateur.set_password("motdepasse-test-123")
    utilisateur.save()
    return utilisateur


class HistoriqueTestCase(TestCase):
    """Page Mon historique : seulement l'historique du citoyen."""

    def setUp(self):
        self.utilisateur = _creer_utilisateur("citoyen@test.ma")
        self.autre = _creer_utilisateur("autre@test.ma")
        self.question = creer_question(
            "1. Etape un de test.", "Piece un de test."
        )
        HistoriqueRecherche.objects.create(
            utilisateur=self.utilisateur,
            question_texte="Question de test posee par le citoyen",
            langue="fr",
            question_selectionnee=self.question,
            statut_reponse=STATUT_REPONSE,
            version_corpus=1,
        )
        HistoriqueRecherche.objects.create(
            utilisateur=self.autre,
            question_texte="Question de test de l'autre citoyen",
            langue="fr",
            statut_reponse="je_ne_sais_pas",
            version_corpus=1,
        )

    def test_sans_compte_redirige(self):
        reponse = self.client.get(reverse("parcours:mon_historique"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/se-connecter/", reponse.url)

    def test_seulement_son_historique(self):
        self.client.force_login(self.utilisateur)
        reponse = self.client.get(reverse("parcours:mon_historique"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse, "Question de test posee par le citoyen"
        )
        self.assertContains(reponse, "Question de test numero 1")
        self.assertNotContains(
            reponse, "Question de test de l'autre citoyen"
        )
        self.assertContains(reponse, AVERTISSEMENT)


class FavorisTestCase(TestCase):
    """Ajout et retrait de favoris, sans doublon."""

    def setUp(self):
        self.utilisateur = _creer_utilisateur("citoyen@test.ma")
        self.question = creer_question(
            "1. Etape un de test.", "Piece un de test."
        )
        self.client.force_login(self.utilisateur)

    def test_ajouter_puis_retirer(self):
        url = reverse(
            "parcours:basculer_favori", args=[self.question.id]
        )
        reponse = self.client.post(url, {})
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(
            Favori.objects.filter(
                utilisateur=self.utilisateur, question=self.question
            ).exists()
        )
        reponse = self.client.post(url, {})
        self.assertEqual(reponse.status_code, 302)
        self.assertFalse(
            Favori.objects.filter(
                utilisateur=self.utilisateur, question=self.question
            ).exists()
        )

    def test_pas_de_doublon(self):
        Favori.objects.create(
            utilisateur=self.utilisateur, question=self.question
        )
        reponse = self.client.post(
            reverse(
                "parcours:basculer_favori", args=[self.question.id]
            ),
            {},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(
            Favori.objects.filter(
                utilisateur=self.utilisateur, question=self.question
            ).count(),
            0,
        )

    def test_page_favoris(self):
        Favori.objects.create(
            utilisateur=self.utilisateur, question=self.question
        )
        reponse = self.client.get(reverse("parcours:mes_favoris"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Question de test numero 1")
        self.assertContains(reponse, AVERTISSEMENT)

    def test_favori_question_introuvable(self):
        reponse = self.client.post(
            reverse("parcours:basculer_favori", args=[99999]), {}
        )
        self.assertEqual(reponse.status_code, 404)

    def test_favori_sans_compte_redirige(self):
        self.client.logout()
        reponse = self.client.post(
            reverse(
                "parcours:basculer_favori", args=[self.question.id]
            ),
            {},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/se-connecter/", reponse.url)


class AbonnementTestCase(TestCase):
    """Page abonnement : prix lus dans la configuration, regle
    tout le monde paie, aucun paiement code."""

    def test_prix_et_regle(self):
        reponse = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "149 DH par mois")
        self.assertContains(reponse, "1 499 DH par an")
        self.assertContains(reponse, "formule Gratuite temporaire est disponible")
        self.assertNotContains(reponse, "Tout le monde paie")
        self.assertContains(reponse, AVERTISSEMENT)

    def test_prix_lus_dans_la_configuration(self):
        tarifs = settings.MIZANE_TARIFS
        self.assertEqual(tarifs["citoyen_mensuel_ttc_dh"], 149)
        self.assertEqual(tarifs["citoyen_annuel_ttc_dh"], 1499)

    def test_aucun_formulaire_de_paiement(self):
        reponse = self.client.get(reverse("parcours:abonnement"))
        self.assertNotContains(reponse, "<form")
        self.assertNotContains(reponse, "carte bancaire")

    def test_comparatif_paliers_avocat(self):
        """Lot 5 (test avocat live 2026-12-08) : la page Abonnement
        affiche le comparatif des paliers avocat, prix tires de
        MIZANE_TARIFS."""
        reponse = self.client.get(
            reverse("parcours:abonnement") + "?role=avocat"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Que contient chaque palier avocat ?")
        self.assertContains(reponse, "Palier 1")
        self.assertContains(reponse, "Palier 2")
        self.assertContains(reponse, "Palier 3")
        self.assertContains(reponse, "499 DH/mois")
        self.assertContains(reponse, "999 DH/mois")
        self.assertContains(reponse, "1 999 DH/mois")
        self.assertContains(reponse, "Exports CSV / ICS")
        self.assertContains(reponse, "999 DH")
        self.assertContains(reponse, "Frais d'entrée")

    def test_comparatif_paliers_absent_pour_citoyen(self):
        reponse = self.client.get(
            reverse("parcours:abonnement") + "?role=citoyen"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Que contient chaque palier avocat ?")


class FormuleGratuiteTestCase(TestCase):
    """Carte Gratuite : un compte existant peut la choisir sur la
    page abonnements, sans paiement et sans abonnement payant."""

    def _creer_avocat(self, email):
        from comptes.models import Avocat

        utilisateur = _creer_utilisateur(email)
        utilisateur.role = "avocat"
        utilisateur.save()
        Avocat.objects.create(
            utilisateur=utilisateur,
            nom_complet="Avocat Gratuit",
            ville="Casablanca",
            barreau="Casablanca",
        )
        return utilisateur

    def test_cartes_gratuites_visibles_sans_compte(self):
        reponse = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Formule gratuite citoyen")
        self.assertContains(reponse, "Formule gratuite avocat")
        self.assertContains(reponse, "0 DH")
        self.assertContains(reponse, "formule=gratuit")
        self.assertContains(reponse, "palier=gratuit")

    def test_carte_gratuite_filtree_par_role(self):
        reponse = self.client.get(
            reverse("parcours:abonnement") + "?role=citoyen"
        )
        self.assertContains(reponse, "Formule gratuite citoyen")
        self.assertNotContains(reponse, "Formule gratuite avocat")
        reponse = self.client.get(
            reverse("parcours:abonnement") + "?role=avocat"
        )
        self.assertContains(reponse, "Formule gratuite avocat")
        self.assertNotContains(reponse, "Formule gratuite citoyen")

    def test_citoyen_choisit_gratuit(self):
        from paiements.models import Abonnement, Paiement

        utilisateur = _creer_utilisateur("gratuit-citoyen@test.ma")
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("parcours:abonnement"),
            {"type_abonnement": "gratuit_citoyen"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse.url, reverse("comptes:page_profil"))
        utilisateur.refresh_from_db()
        self.assertTrue(utilisateur.formule_gratuite)
        self.assertEqual(
            self.client.session.get("mizane_formule_gratuite"), "citoyen"
        )
        self.assertEqual(Abonnement.objects.count(), 0)
        self.assertEqual(Paiement.objects.count(), 0)
        for chemin in ("/parcours/", "/recherche/", "/comptes/mon-compte/"):
            reponse = self.client.get(chemin)
            self.assertEqual(reponse.status_code, 200, chemin)
        profil = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(profil.status_code, 200)
        self.assertContains(profil, "Formule active : Gratuite")
        page_abonnement = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(page_abonnement.status_code, 200)
        self.assertContains(page_abonnement, "Abonnement actif")
        self.assertContains(page_abonnement, "Formule Gratuite")

    def test_texte_abonnement_mentionne_formule_gratuite_temporaire(self):
        reponse = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse, "formule Gratuite temporaire est disponible"
        )
        self.assertNotContains(reponse, "pas d'accès gratuit, pas d'essai")

    def test_avocat_choisit_gratuit(self):
        from paiements.models import Abonnement, Paiement

        utilisateur = self._creer_avocat("gratuit-avocat@test.ma")
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("parcours:abonnement"),
            {"type_abonnement": "gratuit_avocat"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(reponse.url, reverse("comptes:page_profil"))
        utilisateur.refresh_from_db()
        self.assertTrue(utilisateur.formule_gratuite)
        self.assertEqual(
            self.client.session.get("mizane_formule_gratuite"), "avocat"
        )
        self.assertEqual(Abonnement.objects.count(), 0)
        self.assertEqual(Paiement.objects.count(), 0)
        reponse = self.client.get(reverse("dossiers:page_cockpit_avocat_f3"))
        self.assertEqual(reponse.status_code, 200)
        profil = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(profil.status_code, 200)
        self.assertContains(profil, "Formule active : Gratuite")
        page_abonnement = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(page_abonnement.status_code, 200)
        self.assertContains(page_abonnement, "Abonnement actif")
        self.assertContains(page_abonnement, "Formule Gratuite")

    def test_cartes_avocat_mensuelles_seulement(self):
        """Cartes avocat alignees sur l'inscription (decision
        2026-12-08) : Gratuit + 3 paliers mensuels seulement, pas
        de cartes trimestrielles ni annuelles."""
        reponse = self.client.get(
            reverse("parcours:abonnement") + "?role=avocat"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Formule gratuite avocat")
        self.assertContains(reponse, "Pro palier 1 mensuel")
        self.assertContains(reponse, "Pro palier 2 mensuel")
        self.assertContains(reponse, "Pro palier 3 mensuel")
        for absente in (
            "Pro palier 1 trimestriel",
            "Pro palier 1 annuel",
            "Pro palier 2 trimestriel",
            "Pro palier 2 annuel",
            "Pro palier 3 trimestriel",
            "Pro palier 3 annuel",
        ):
            self.assertNotContains(reponse, absente)

    def test_carte_active_marquee_pour_gratuit(self):
        """La carte de la formule active porte le badge
        Formule active ; sans compte connecte, aucun badge."""
        reponse = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Formule active")
        utilisateur = self._creer_avocat("actif-gratuit@test.ma")
        utilisateur.formule_gratuite = True
        utilisateur.save(update_fields=["formule_gratuite"])
        self.client.force_login(utilisateur)
        reponse = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Formule active")

    def test_mon_compte_avocat_affiche_formule_active_palier(self):
        """Mon compte affiche la formule active d'un avocat sans
        Gratuite : palier et prix mensuel."""
        from comptes.models import Avocat

        utilisateur = self._creer_avocat("actif-palier2@test.ma")
        Avocat.objects.filter(utilisateur=utilisateur).update(palier=2)
        self.client.force_login(utilisateur)
        reponse = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse, "Formule active : Palier 2 - 999 DH/mois"
        )

    def test_mauvais_role_refuse(self):
        utilisateur = _creer_utilisateur("gratuit-refus@test.ma")
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("parcours:abonnement"),
            {"type_abonnement": "gratuit_avocat"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Formule réservée aux avocats.")
        utilisateur.refresh_from_db()
        self.assertFalse(utilisateur.formule_gratuite)

    def test_anonyme_redirige_connexion(self):
        reponse = self.client.post(
            reverse("parcours:abonnement"),
            {"type_abonnement": "gratuit_citoyen"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/se-connecter/", reponse.url)
