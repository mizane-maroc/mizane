"""Tests des vues F4 (lot 2) : liste, creation, marquer traitee,
calcul sans enregistrement. Criteres 4.3-2 a 4.3-5 verifies aussi
par l'interface : avertissement permanent, note sur les fetes
religieuses, mention du report affichee.
"""
import json
from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from alertes import services
from alertes.models import DetailDelai
from comptes.models import Avocat, JetonAPI
from corpus.models import JourFerie
from dossiers.models import AlerteDelai, DossierF8

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"

# Horloge figee pour les tests de couleur F4 : un mercredi a 10h00.
# Le lendemain (jeudi) 23h59 est a moins de 48h sans etre un week-end,
# et le lundi suivant est a 5 jours, sans jour ferie en base de test :
# les couleurs rouge et orange deviennent deterministes, independantes
# du jour et de l heure d execution.
MAINTENANT_FIGE = timezone.make_aware(datetime(2026, 11, 18, 10, 0))


def _creer_avocat(email, mot_de_passe=MOT_DE_PASSE):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password(mot_de_passe)
    utilisateur.save()
    avocat = Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=1,
    )
    return utilisateur, avocat


class TestListeAlertes(TestCase):
    def setUp(self):
        self.client = Client()
        self.utilisateur, self.avocat = _creer_avocat(
            "avocat-liste@exemple.ma"
        )
        self.client.force_login(self.utilisateur)

    def test_liste_exige_connexion(self):
        client_anonyme = Client()
        reponse = client_anonyme.get(reverse("alertes:liste"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("/comptes/se-connecter/", reponse["Location"])

    def test_liste_affiche_avertissement_et_note_fetes(self):
        reponse = self.client.get(reverse("alertes:liste"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, services.AVERTISSEMENT, html=True)
        self.assertContains(reponse, services.NOTE_FETES_RELIGIEUSES)

    def test_liste_affiche_couleur_rouge_a_24h(self):
        AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Delai urgent de test",
            date_limite=timezone.now() + timedelta(hours=24),
        )
        reponse = self.client.get(reverse("alertes:liste"))
        self.assertContains(reponse, "Delai urgent de test")
        self.assertContains(reponse, "couleur-rouge")
        self.assertContains(reponse, "moins de 48h")

    def test_liste_affiche_couleur_orange_a_5_jours(self):
        AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Delai moyen de test",
            date_limite=timezone.now() + timedelta(days=5),
        )
        reponse = self.client.get(reverse("alertes:liste"))
        self.assertContains(reponse, "Delai moyen de test")
        self.assertContains(reponse, "couleur-orange")
        self.assertContains(reponse, "entre 48h et 7 jours")

    def test_liste_ne_montre_que_ses_alertes(self):
        _, autre_avocat = _creer_avocat("autre@exemple.ma")
        AlerteDelai.objects.create(
            avocat=autre_avocat,
            libelle="Delai d'un autre avocat",
            date_limite=timezone.now() + timedelta(days=5),
        )
        AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Mon delai de test",
            date_limite=timezone.now() + timedelta(days=5),
        )
        reponse = self.client.get(reverse("alertes:liste"))
        self.assertContains(reponse, "Mon delai de test")
        self.assertNotContains(reponse, "Delai d'un autre avocat")

    def test_liste_affiche_mention_du_report(self):
        JourFerie.objects.create(
            date=date(2026, 1, 1),
            libelle="1er janvier",
            type_jour="fixe",
            annee=2026,
        )
        alerte = AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Delai du 1er janvier de test",
            date_limite=timezone.make_aware(
                timezone.datetime(2026, 1, 2, 23, 59)
            ),
        )
        DetailDelai.objects.create(
            alerte=alerte,
            type_delai="recours de test",
            date_limite_saisie=date(2026, 1, 1),
            reporte=True,
            mention_report=(
                "Date limite tombee un 1er janvier (1 janvier 2026) : "
                "reportee au 2 janvier 2026, premier jour ouvrable "
                "suivant."
            ),
        )
        reponse = self.client.get(reverse("alertes:liste"))
        self.assertContains(reponse, "reportee au 2 janvier 2026")


class TestNouvelleAlerte(TestCase):
    def setUp(self):
        self.client = Client()
        self.utilisateur, self.avocat = _creer_avocat(
            "avocat-nouveau@exemple.ma"
        )
        self.client.force_login(self.utilisateur)

    def test_formulaire_affiche_avertissement_et_note(self):
        reponse = self.client.get(reverse("alertes:nouveau"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, services.AVERTISSEMENT, html=True)
        self.assertContains(reponse, services.NOTE_FETES_RELIGIEUSES)

    def test_creation_avec_date_limite_1er_janvier(self):
        JourFerie.objects.create(
            date=date(2026, 1, 1),
            libelle="1er janvier",
            type_jour="fixe",
            annee=2026,
        )
        reponse = self.client.post(
            reverse("alertes:nouveau"),
            {
                "libelle": "Recours de test",
                "type_delai": "recours de test",
                "date_limite": "2026-01-01",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        alerte = AlerteDelai.objects.get(libelle="Recours de test")
        self.assertEqual(alerte.avocat, self.avocat)
        self.assertEqual(alerte.date_limite.date(), date(2026, 1, 2))
        detail = alerte.detail
        self.assertEqual(detail.type_delai, "recours de test")
        self.assertEqual(detail.date_limite_saisie, date(2026, 1, 1))
        self.assertTrue(detail.reporte)
        self.assertIn("2 janvier 2026", detail.mention_report)

    def test_creation_avec_date_depart_et_duree(self):
        reponse = self.client.post(
            reverse("alertes:nouveau"),
            {
                "libelle": "Reponse de test",
                "type_delai": "reponse de test",
                "date_depart": "2026-11-18",
                "duree_jours": "5",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        alerte = AlerteDelai.objects.get(libelle="Reponse de test")
        self.assertEqual(alerte.date_limite.date(), date(2026, 11, 23))
        self.assertEqual(alerte.detail.date_depart, date(2026, 11, 18))
        self.assertEqual(alerte.detail.duree_jours, 5)

    def test_creation_avec_dossier_lie(self):
        from comptes.models import Citoyen

        utilisateur_citoyen = Utilisateur(
            email="citoyen@exemple.ma", role="citoyen"
        )
        utilisateur_citoyen.set_password(MOT_DE_PASSE)
        utilisateur_citoyen.save()
        citoyen = Citoyen.objects.create(
            utilisateur=utilisateur_citoyen,
            nom_complet="Citoyen Test",
        )
        dossier = DossierF8.objects.create(
            citoyen=citoyen,
            avocat=self.avocat,
            titre="Dossier de test",
            faits_resumes="Faits de test.",
        )
        reponse = self.client.post(
            reverse("alertes:nouveau"),
            {
                "libelle": "Delai lie de test",
                "type_delai": "recours de test",
                "date_limite": "2026-12-01",
                "dossier": str(dossier.pk),
            },
        )
        self.assertEqual(reponse.status_code, 302)
        alerte = AlerteDelai.objects.get(libelle="Delai lie de test")
        self.assertEqual(alerte.dossier, dossier)

    def test_creation_sans_date_refusee(self):
        reponse = self.client.post(
            reverse("alertes:nouveau"),
            {"libelle": "Delai sans date", "type_delai": "test"},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            AlerteDelai.objects.filter(
                libelle="Delai sans date"
            ).count(),
            0,
        )

    def test_creation_date_limite_et_calcul_refusee(self):
        reponse = self.client.post(
            reverse("alertes:nouveau"),
            {
                "libelle": "Delai ambigu",
                "type_delai": "test",
                "date_limite": "2026-12-01",
                "date_depart": "2026-11-18",
                "duree_jours": "5",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            AlerteDelai.objects.filter(libelle="Delai ambigu").count(),
            0,
        )

    def test_citoyen_peut_enregistrer_une_alerte_f4(self):
        utilisateur_citoyen = Utilisateur(
            email="citoyen2@exemple.ma", role="citoyen"
        )
        utilisateur_citoyen.set_password(MOT_DE_PASSE)
        utilisateur_citoyen.save()
        client_citoyen = Client()
        client_citoyen.force_login(utilisateur_citoyen)
        reponse = client_citoyen.get(reverse("alertes:nouveau"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, services.AVERTISSEMENT, html=True)
        self.assertContains(reponse, "Enregistrer le délai")
        reponse = client_citoyen.post(
            reverse("alertes:nouveau"),
            {
                "libelle": "Delai citoyen",
                "type_delai": "mise_en_demeure",
                "date_limite": "2027-01-15",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        alerte = AlerteDelai.objects.get(libelle="Delai citoyen")
        self.assertEqual(alerte.utilisateur, utilisateur_citoyen)
        self.assertIsNone(alerte.avocat)


class TestMarquerTraitee(TestCase):
    def setUp(self):
        self.client = Client()
        self.utilisateur, self.avocat = _creer_avocat(
            "avocat-traitee@exemple.ma"
        )
        self.client.force_login(self.utilisateur)
        self.alerte = AlerteDelai.objects.create(
            avocat=self.avocat,
            libelle="Delai a traiter",
            date_limite=timezone.now() + timedelta(days=5),
        )

    def test_marquer_traitee(self):
        reponse = self.client.post(
            reverse("alertes:marquer_traitee", args=[self.alerte.pk])
        )
        self.assertEqual(reponse.status_code, 302)
        self.alerte.refresh_from_db()
        self.assertEqual(self.alerte.statut, AlerteDelai.STATUT_TRAITEE)

    def test_marquer_traitee_alerte_d_un_autre_avocat_404(self):
        _, autre_avocat = _creer_avocat("autre2@exemple.ma")
        alerte_autre = AlerteDelai.objects.create(
            avocat=autre_avocat,
            libelle="Delai d'un autre avocat",
            date_limite=timezone.now() + timedelta(days=5),
        )
        reponse = self.client.post(
            reverse("alertes:marquer_traitee", args=[alerte_autre.pk])
        )
        self.assertEqual(reponse.status_code, 404)


class TestCalculerDelai(TestCase):
    def setUp(self):
        utilisateur = Utilisateur(
            email="api@exemple.ma", role="citoyen"
        )
        utilisateur.set_password(MOT_DE_PASSE)
        utilisateur.save()
        _jeton, self.cle_jeton = JetonAPI.emettre(utilisateur)

    def _entete_jeton(self):
        """En-tete Authorization du jeton API de test."""
        return {"HTTP_AUTHORIZATION": f"Token {self.cle_jeton}"}

    def test_calcul_sans_jeton_401(self):
        demain = (timezone.now() + timedelta(days=1)).date()
        reponse = self.client.get(
            reverse("alertes:calculer"),
            {"date_limite": demain.isoformat()},
        )
        self.assertEqual(reponse.status_code, 401)
        self.assertIn("Token", json.loads(reponse.content)["detail"])

    def test_calcul_get_date_limite_rouge(self):
        with patch(
            "alertes.views.timezone.now", return_value=MAINTENANT_FIGE
        ):
            reponse = self.client.get(
                reverse("alertes:calculer"),
                {"date_limite": "2026-11-19"},
                **self._entete_jeton(),
            )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["couleur"], "rouge")
        self.assertFalse(donnees["reporte"])
        self.assertEqual(
            donnees["avertissement"], services.AVERTISSEMENT
        )
        self.assertEqual(
            donnees["note_fetes_religieuses"],
            services.NOTE_FETES_RELIGIEUSES,
        )

    def test_calcul_get_date_limite_orange_5_jours(self):
        with patch(
            "alertes.views.timezone.now", return_value=MAINTENANT_FIGE
        ):
            reponse = self.client.get(
                reverse("alertes:calculer"),
                {"date_limite": "2026-11-23"},
                **self._entete_jeton(),
            )
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["couleur"], "orange")

    def test_calcul_1er_janvier_report(self):
        JourFerie.objects.create(
            date=date(2026, 1, 1),
            libelle="1er janvier",
            type_jour="fixe",
            annee=2026,
        )
        reponse = self.client.get(
            reverse("alertes:calculer"),
            {"date_limite": "2026-01-01"},
            **self._entete_jeton(),
        )
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["date_limite_saisie"], "2026-01-01")
        self.assertEqual(donnees["date_limite_retenue"], "2026-01-02")
        self.assertTrue(donnees["reporte"])
        self.assertIn("2 janvier 2026", donnees["mention_report"])

    def test_calcul_post_depart_et_duree(self):
        reponse = self.client.post(
            reverse("alertes:calculer"),
            data=json.dumps(
                {"date_depart": "2026-11-18", "duree_jours": 5}
            ),
            content_type="application/json",
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["date_limite_retenue"], "2026-11-23")

    def test_calcul_sans_parametre_400(self):
        reponse = self.client.get(
            reverse("alertes:calculer"), **self._entete_jeton()
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("erreur", json.loads(reponse.content))

    def test_calcul_date_invalide_400(self):
        reponse = self.client.get(
            reverse("alertes:calculer"),
            {"date_limite": "pas-une-date"},
            **self._entete_jeton(),
        )
        self.assertEqual(reponse.status_code, 400)

    def test_calcul_ne_cree_rien_en_base(self):
        self.client.get(
            reverse("alertes:calculer"),
            {"date_limite": "2026-12-01"},
            **self._entete_jeton(),
        )
        self.assertEqual(AlerteDelai.objects.count(), 0)
        self.assertEqual(DetailDelai.objects.count(), 0)
