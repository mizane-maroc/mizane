"""Tests des pages HTML comptes."""
import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from comptes.models import Citoyen

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


class PagesComptesTests(TestCase):
    def test_pages_comptes_publiques_200(self):
        for nom, texte in [
            ("comptes:page_inscription", "Créer un compte"),
            ("comptes:page_connexion", "Se connecter"),
        ]:
            reponse = self.client.get(reverse(nom))
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, texte)
        accueil = self.client.get(reverse("parcours:accueil"))
        self.assertContains(accueil, "Créer un compte")
        self.assertContains(accueil, "Se connecter")

    def test_en_tete_connexion_visible_en_mobile(self):
        # Lot 4 : "Se connecter" etait en "hidden sm:inline-flex",
        # donc invisible sur telephone (plainte de Moulay). Il doit
        # etre visible a toutes les largeurs, et la barre d'action
        # mobile doit aussi l'offrir a un visiteur deconnecte.
        reponse = self.client.get(reverse("parcours:accueil"))
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode()
        lien = re.search(
            r'<a[^>]*href="/comptes/se-connecter/"[^>]*>', contenu
        )
        self.assertIsNotNone(lien)
        self.assertNotIn("hidden", lien.group(0))
        barre = re.search(
            r'<nav class="mobile-action-bar".*?</nav>', contenu, re.S
        )
        self.assertIsNotNone(barre)
        self.assertIn("Se connecter", barre.group(0))
        self.assertIn("Créer un compte", barre.group(0))

    def test_inscription_citoyen_masque_champs_avocat(self):
        reponse = self.client.get(reverse("comptes:page_inscription") + "?role=citoyen")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'id="champs-avocat" hidden')
        self.assertContains(reponse, 'id="champs-mre"')
        self.assertNotContains(reponse, 'id="champs-mre" hidden')
        self.assertContains(reponse, 'id="champs-citoyen"')
        self.assertNotContains(reponse, 'id="champs-citoyen" hidden')
        self.assertContains(reponse, "149 DH par mois")
        self.assertContains(reponse, "1 499 DH par an")

    def test_inscription_bascule_role_avocat_affiche_barreau(self):
        # Lot 1 (test avocat live 2026-12-08) : choisir "Avocat" doit
        # afficher le bloc avocat (barreau, annees, cabinet, palier,
        # specialites). Le formulaire exige le barreau cote serveur,
        # il doit donc etre visible cote navigateur des le choix du role.
        reponse = self.client.get(reverse("comptes:page_inscription"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "basculerRole")
        self.assertContains(reponse, 'select[name="role"]')
        self.assertContains(reponse, 'name="barreau"')
        self.assertContains(reponse, 'id="champs-avocat"')
        # Correctif 2026-12-08 00:25 (vu par Moulay) : la bascule
        # utilise display en ligne, car la classe Tailwind "flex"
        # du bloc MRE ecrasait l'attribut hidden et la case MRE
        # restait visible avec le role Avocat.
        self.assertContains(reponse, "afficherBloc")
        self.assertContains(reponse, 'bloc.style.display')

    def test_inscription_citoyen_formule_annuelle_preselectionnee(self):
        reponse = self.client.get(
            reverse("comptes:page_inscription") + "?role=citoyen&formule=citoyen_annuel"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'value="citoyen_annuel" selected')

    def test_inscription_avocat_paliers_simples_mensuels_seulement(self):
        reponse = self.client.get(
            reverse("comptes:page_inscription") + "?role=avocat&palier=2&periode=mensuel"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Palier 2 : 999 DH par mois")
        self.assertNotContains(reponse, "2 759 DH pour 3 mois")
        self.assertNotContains(reponse, "9 999 DH par an")
        self.assertNotContains(reponse, 'value="2-trimestriel"')
        self.assertNotContains(reponse, 'value="2-annuel"')
        self.assertContains(reponse, 'value="2-mensuel" selected')
        self.assertContains(reponse, 'value="gratuit"')
        self.assertContains(reponse, 'id="champs-avocat"')
        self.assertNotContains(reponse, 'id="champs-avocat" hidden')
        self.assertContains(reponse, 'id="champs-mre" hidden style="display:none"')
        self.assertContains(reponse, 'id="champs-citoyen" hidden')
        self.assertNotContains(reponse, "Si tu es avocat")

    def test_inscription_html_cree_citoyen_mre(self):
        reponse = self.client.post(
            reverse("comptes:page_inscription"),
            {
                "role": "citoyen",
                "nom_complet": "Citoyen HTML",
                "email": "citoyen.html@example.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "ville": "Casablanca",
                "pays_residence": "France",
                "est_mre": "1",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        citoyen = Citoyen.objects.get()
        self.assertTrue(citoyen.est_mre)

    def test_inscription_formule_gratuite_proposee_citoyen_et_avocat(self):
        reponse = self.client.get(reverse("comptes:page_inscription") + "?role=citoyen&formule=gratuit")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'value="gratuit" selected')
        self.assertContains(reponse, "149 DH par mois")
        self.assertContains(reponse, "1 499 DH par an")
        reponse = self.client.get(reverse("comptes:page_inscription") + "?role=avocat&palier=gratuit")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'value="gratuit" selected')
        self.assertContains(reponse, "Palier 1 : 499 DH par mois")
        self.assertContains(reponse, "Palier 3 : 1 999 DH par mois")

    def test_inscription_citoyen_gratuit_puis_navigation_sans_blocage(self):
        from paiements.models import Abonnement, Paiement

        reponse = self.client.post(
            reverse("comptes:page_inscription"),
            {
                "role": "citoyen",
                "nom_complet": "Citoyen Gratuit",
                "email": "citoyen.gratuit@example.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "ville": "Casablanca",
                "abonnement_citoyen": "gratuit",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(Abonnement.objects.count(), 0)
        self.assertEqual(Paiement.objects.count(), 0)
        self.assertEqual(self.client.session.get("mizane_formule_gratuite"), "citoyen")
        for nom in ("parcours:accueil", "recherche:page_recherche", "comptes:page_profil"):
            page = self.client.get(reverse(nom))
            self.assertEqual(page.status_code, 200, nom)

    def test_inscription_avocat_gratuit_puis_cockpit_sans_blocage(self):
        from paiements.models import Abonnement, Paiement

        reponse = self.client.post(
            reverse("comptes:page_inscription"),
            {
                "role": "avocat",
                "nom_complet": "Avocat Gratuit",
                "email": "avocat.gratuit@example.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "ville": "Casablanca",
                "barreau": "Casablanca",
                "palier_periode": "gratuit",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(Abonnement.objects.count(), 0)
        self.assertEqual(Paiement.objects.count(), 0)
        self.assertEqual(self.client.session.get("mizane_formule_gratuite"), "avocat")
        for nom in ("parcours:accueil", "recherche:page_recherche", "comptes:page_profil", "dossiers:page_cockpit_avocat_f3"):
            page = self.client.get(reverse(nom))
            self.assertEqual(page.status_code, 200, nom)

    def test_connexion_html_et_profil(self):
        utilisateur = Utilisateur(email="citoyen.login@example.ma", role="citoyen")
        utilisateur.set_password(MOT_DE_PASSE)
        utilisateur.save()
        Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Citoyen Login")
        reponse = self.client.post(
            reverse("comptes:page_connexion"),
            {"identifiant": "citoyen.login@example.ma", "mot_de_passe": MOT_DE_PASSE},
        )
        self.assertEqual(reponse.status_code, 302)
        profil = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(profil.status_code, 200)
        self.assertContains(profil, "Citoyen Login")
        self.assertContains(profil, "Mon compte")

    def test_profil_citoyen_affiche_categories_espace_citoyen(self):
        utilisateur = Utilisateur(email="citoyen.profil@example.ma", role="citoyen")
        utilisateur.set_password(MOT_DE_PASSE)
        utilisateur.save()
        Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Citoyen Profil")
        self.client.force_login(utilisateur)
        reponse = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Comprendre")
        self.assertContains(reponse, "Rechercher une réponse")
        self.assertContains(reponse, "Préparer")
        self.assertContains(reponse, "Passeport de preuves")


class AbonnementPageTests(TestCase):
    def test_abonnement_role_citoyen_sans_paliers_avocat(self):
        reponse = self.client.get(reverse("parcours:abonnement") + "?role=citoyen")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Citoyen mensuel")
        self.assertNotContains(reponse, "Pro palier 1 mensuel")
        self.assertNotContains(reponse, "Avocats : 499")

    def test_abonnement_role_avocat_sans_formules_citoyen(self):
        reponse = self.client.get(reverse("parcours:abonnement") + "?role=avocat")
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Pro palier 1 mensuel")
        self.assertNotContains(reponse, "Citoyen mensuel")
        self.assertNotContains(reponse, "Citoyens : 149")
    def test_abonnement_page_formules_et_paiement_attente(self):
        reponse = self.client.get(reverse("parcours:abonnement"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Citoyen mensuel")
        self.assertContains(reponse, "Pro palier 3 mensuel")
        self.assertContains(reponse, "Créer un compte")
        utilisateur = Utilisateur(email="abonne.html@example.ma", role="citoyen")
        utilisateur.set_password(MOT_DE_PASSE)
        utilisateur.save()
        Citoyen.objects.create(utilisateur=utilisateur, nom_complet="Abonne HTML")
        self.client.force_login(utilisateur)
        reponse = self.client.post(
            reverse("parcours:abonnement"),
            {"type_abonnement": "citoyen_mensuel", "moyen": "especes"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Paiement créé en attente")
        self.assertContains(reponse, "Code espèces")


class InscriptionGratuiteParDefautTests(TestCase):
    """En acces ouvert, la formule Gratuite est preselectionnee (lot B1)."""

    def test_gratuite_preselectionnee_citoyen_et_avocat(self):
        for role in ("citoyen", "avocat"):
            reponse = self.client.get(
                reverse("comptes:page_inscription") + "?role=" + role
            )
            self.assertEqual(reponse.status_code, 200)
            self.assertContains(reponse, 'value="gratuit" selected')

    def test_formule_payante_choisie_reste_prioritaire(self):
        reponse = self.client.get(
            reverse("comptes:page_inscription")
            + "?role=citoyen&formule=citoyen_annuel"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'value="citoyen_annuel" selected')
        bloc = re.search(
            r'id="champs-citoyen".*?</select>', reponse.content.decode(), re.S
        )
        self.assertIsNotNone(bloc)
        self.assertNotIn('value="gratuit" selected', bloc.group(0))

    def test_sans_acces_ouvert_mensuel_reste_par_defaut(self):
        from django.test import override_settings

        with override_settings(MIZANE_ACCES_OUVERT=False):
            reponse = self.client.get(
                reverse("comptes:page_inscription") + "?role=citoyen"
            )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'value="citoyen_mensuel" selected')


class InscriptionGratuitePersisteTests(TestCase):
    """La Gratuite choisie a l'inscription est enregistree sur le
    compte (lot 3) : elle survit au changement de navigateur, et
    Mon compte affiche la formule active."""

    def test_inscription_avocat_gratuit_persiste_en_base(self):
        reponse = self.client.post(
            reverse("comptes:page_inscription"),
            {
                "role": "avocat",
                "nom_complet": "Avocat Gratuit Inscrit",
                "email": "avocat-gratuit-inscrit@example.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "ville": "Casablanca",
                "barreau": "Casablanca",
                "palier_periode": "gratuit",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        utilisateur = Utilisateur.objects.get(
            email="avocat-gratuit-inscrit@example.ma"
        )
        self.assertTrue(utilisateur.formule_gratuite)
        profil = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(profil.status_code, 200)
        self.assertContains(profil, "Formule active : Gratuite")

    def test_inscription_citoyen_gratuit_persiste_en_base(self):
        reponse = self.client.post(
            reverse("comptes:page_inscription"),
            {
                "role": "citoyen",
                "nom_complet": "Citoyen Gratuit Inscrit",
                "email": "citoyen-gratuit-inscrit@example.ma",
                "mot_de_passe": MOT_DE_PASSE,
                "ville": "Rabat",
                "abonnement_citoyen": "gratuit",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        utilisateur = Utilisateur.objects.get(
            email="citoyen-gratuit-inscrit@example.ma"
        )
        self.assertTrue(utilisateur.formule_gratuite)
        profil = self.client.get(reverse("comptes:page_profil"))
        self.assertEqual(profil.status_code, 200)
        self.assertContains(profil, "Formule active : Gratuite")
