"""Tests du point A2 (section Nouveautes BO, lot A, P0)."""

from datetime import date

from django.test import TestCase
from django.urls import reverse

from communs.constantes import LANGUE_FR, ROLE_ADMIN, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Utilisateur
from corpus.models import AbonnementDomaineVeille, Domaine, NotificationVeilleBO, VeilleBO


class TestNouveautesBoA2(TestCase):
    """Verifie l'acces admin/avocat pilote, les statuts et les notifications apres publication."""

    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="travail-a2",
            nom="Droit du travail",
        )
        self.admin = Utilisateur.objects.create_user(
            email="admin.a2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_ADMIN,
        )
        self.avocat_pilote = Utilisateur.objects.create_user(
            email="avocat.pilote.a2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        Avocat.objects.create(
            utilisateur=self.avocat_pilote,
            est_pilote=True,
        )

        self.avocat_non_pilote = Utilisateur.objects.create_user(
            email="avocat.nonpilote.a2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        Avocat.objects.create(
            utilisateur=self.avocat_non_pilote,
            est_pilote=False,
        )

        self.citoyen = Utilisateur.objects.create_user(
            email="citoyen.a2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
            langue_preferee=LANGUE_FR,
        )
        AbonnementDomaineVeille.objects.create(
            utilisateur=self.citoyen,
            domaine=self.domaine,
            actif=True,
        )

        self.veille_detecte = VeilleBO.objects.create(
            domaine=self.domaine,
            bo_numero_detecte="7601",
            bo_date_source=date(2026, 11, 10),
            loi_numero="Loi 65-99",
            article_numero="12",
            nature_changement="AJOUTE",
            diff_details={"nature": "AJOUTE"},
            statut="detecte",
        )
        self.veille_validation = VeilleBO.objects.create(
            domaine=self.domaine,
            bo_numero_detecte="7602",
            bo_date_source=date(2026, 11, 12),
            loi_numero="Loi 65-99",
            article_numero="15",
            nature_changement="MODIFIE",
            diff_details={"nature": "MODIFIE"},
            statut="verifie",
        )
        self.veille_publiee = VeilleBO.objects.create(
            domaine=self.domaine,
            bo_numero_detecte="7603",
            bo_date_source=date(2026, 11, 14),
            loi_numero="Loi 65-99",
            article_numero="20",
            nature_changement="ABROGE",
            diff_details={"nature": "ABROGE"},
            statut="publie",
        )

    def test_acces_refuse_au_citoyen(self):
        self.client.force_login(self.citoyen)
        reponse = self.client.get(reverse("corpus:nouveautes_bo"))
        self.assertEqual(reponse.status_code, 403)

    def test_acces_refuse_a_avocat_non_pilote(self):
        self.client.force_login(self.avocat_non_pilote)
        reponse = self.client.get(reverse("corpus:nouveautes_bo"))
        self.assertEqual(reponse.status_code, 403)

    def test_acces_autorise_avocat_pilote_et_statuts_cibles(self):
        self.client.force_login(self.avocat_pilote)
        reponse = self.client.get(reverse("corpus:nouveautes_bo"))
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        statuts = {item["bo_numero"]: item["statut"] for item in donnees["resultats"]}
        self.assertEqual(statuts["7601"], "detecte")
        self.assertEqual(statuts["7602"], "en_validation")
        self.assertEqual(statuts["7603"], "publie")

    def test_notifications_uniquement_apres_publication(self):
        self.client.force_login(self.admin)
        reponse_avant = self.client.get(reverse("corpus:nouveautes_bo"))
        donnees_avant = reponse_avant.json()
        par_bo_avant = {item["bo_numero"]: item for item in donnees_avant["resultats"]}
        self.assertEqual(
            par_bo_avant["7601"]["notifications_apres_publication"], 0
        )
        self.assertEqual(
            par_bo_avant["7602"]["notifications_apres_publication"], 0
        )

        NotificationVeilleBO.objects.create(
            domaine=self.domaine,
            utilisateur=self.citoyen,
            langue=LANGUE_FR,
            titre="Mise a jour dans Droit du travail",
            corps="L'article 20 a ete mis a jour.",
        )

        reponse_apres = self.client.get(reverse("corpus:nouveautes_bo"))
        donnees_apres = reponse_apres.json()
        par_bo_apres = {item["bo_numero"]: item for item in donnees_apres["resultats"]}
        self.assertEqual(
            par_bo_apres["7603"]["notifications_apres_publication"], 1
        )
        self.assertEqual(
            par_bo_apres["7601"]["notifications_apres_publication"], 0
        )
