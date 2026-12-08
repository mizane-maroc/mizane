"""Tests du point I2 (branchement F1 dans la page du Traducteur, lot I)."""

from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from communaute.services_traducteur import MENTION_OBLIGATOIRE
from communs.constantes import PALIER_2, ROLE_AVOCAT, ROLE_CITOYEN
from comptes.models import Avocat, Citoyen, Utilisateur
from dossiers.models import AlerteDelai, Coffre, Piece


class TestPageTraducteurF1I2(TestCase):
    """Verifie l'analyse F1, la mention obligatoire, le depot au Coffre et la creation d'alerte F4."""

    def setUp(self):
        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.i2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Nabil Mansouri",
            ville="Casablanca",
        )
        self.coffre = Coffre.objects.create(
            citoyen=self.citoyen,
            nom="Coffre I2",
        )

        self.user_avocat = Utilisateur.objects.create_user(
            email="avocat.i2@example.com",
            password="MotDePasseTest123!",
            role=ROLE_AVOCAT,
        )
        self.avocat = Avocat.objects.create(
            utilisateur=self.user_avocat,
            nom_complet="Sanae Berrada",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
        )
        self.url = reverse("communaute:page_traducteur_f1")

    def test_get_et_analyse_f1_avec_mention_obligatoire(self):
        reponse_get = self.client.get(self.url)
        self.assertEqual(reponse_get.status_code, 200)
        self.assertContains(reponse_get, MENTION_OBLIGATOIRE)

        reponse_post = self.client.post(
            self.url,
            {
                "action": "analyser",
                "texte": "Signature avec clause de solidarite.",
            },
        )
        self.assertEqual(reponse_post.status_code, 200)
        self.assertContains(reponse_post, "ORANGE")
        self.assertContains(reponse_post, MENTION_OBLIGATOIRE)

    def test_actions_aval_coffre_et_alerte_f4_si_date_fournie(self):
        self.client.force_login(self.user_citoyen)
        date_echeance = (timezone.localdate() + timedelta(days=5)).isoformat()
        fichier = SimpleUploadedFile(
            "acte_i2.txt",
            b"Texte acte pour coffre",
            content_type="text/plain",
        )

        reponse = self.client.post(
            self.url,
            {
                "action": "actions_aval",
                "texte": "Solde de tout compte a verifier.",
                "coffre_id": str(self.coffre.id),
                "fichier_piece": fichier,
                "nom_fichier": "acte_i2.txt",
                "type_delai": "recours",
                "date_limite_saisie": date_echeance,
                "avocat_id": str(self.avocat.id),
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(Piece.objects.filter(coffre=self.coffre).count(), 1)
        self.assertEqual(AlerteDelai.objects.filter(avocat=self.avocat).count(), 1)
        self.assertContains(reponse, "ROUGE")

    def test_page_precise_que_ce_n_est_pas_une_traduction_de_langue(self):
        # Defaut 3 (test avocat live 2026-12-08) : la page se
        # presentait comme un traducteur sans preciser qu'elle
        # analyse les clauses (cahier F1 : Traducteur d'actes
        # officiels par photo), pas une traduction francais-arabe.
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(
            reponse,
            "ce n'est pas une traduction d'une langue à l'autre",
        )

    def test_menu_avocat_destinataire_affiche_le_nom_propre(self):
        # Defaut 9 (test avocat live 2026-12-08) : le menu
        # "Avocat destinataire" affichait la valeur brute
        # "['hamza ']". Le filtre "nettoyer" du PR 22 doit le
        # couvrir ici aussi : la ligne corrompue en base (ecrite
        # sans passer par save) s'affiche propre.
        Avocat.objects.filter(pk=self.avocat.pk).update(
            nom_complet="['hamza ']"
        )
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, ">hamza<")
        self.assertNotContains(reponse, "['hamza ']")
