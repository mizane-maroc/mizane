"""Tests de la bibliotheque personnelle de modeles des avocats."""
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from comptes.models import Avocat, Citoyen
from corpus.models import ModeleActe, ModelePersonnelAvocat


class TestModelesPersonnels(TestCase):
    def setUp(self):
        self.user_a = get_user_model().objects.create_user(
            email="avocat-a@test.ma", password="motdepasse-test"
        )
        self.avocat_a = Avocat.objects.create(
            utilisateur=self.user_a,
            nom_complet="Avocat A",
            ville="Casablanca",
            barreau="Casablanca",
        )
        self.user_b = get_user_model().objects.create_user(
            email="avocat-b@test.ma", password="motdepasse-test"
        )
        self.avocat_b = Avocat.objects.create(
            utilisateur=self.user_b,
            nom_complet="Avocat B",
            ville="Rabat",
            barreau="Rabat",
        )
        self.modele_a = ModelePersonnelAvocat.objects.create(
            avocat=self.avocat_a,
            titre="Ma mise en demeure bail",
            type_acte="mise_en_demeure",
            texte="Mise en demeure de {nom} a {ville}.",
        )

    def test_avocat_cree_et_liste_ses_modeles(self):
        self.client.force_login(self.user_a)
        reponse = self.client.post(
            reverse("corpus:page_mes_modeles"),
            {
                "titre": "Requete expulsion",
                "type_acte": "requete",
                "texte": "Requete de {nom}.",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(
            ModelePersonnelAvocat.objects.filter(
                avocat=self.avocat_a, titre="Requete expulsion"
            ).exists()
        )
        page = self.client.get(reverse("corpus:page_mes_modeles"))
        self.assertContains(page, "Ma mise en demeure bail")
        self.assertContains(page, "Requete expulsion")

    def test_avocat_ne_voit_pas_les_modeles_d_un_autre(self):
        self.client.force_login(self.user_b)
        page = self.client.get(reverse("corpus:page_mes_modeles"))
        self.assertNotContains(page, "Ma mise en demeure bail")
        modification = self.client.get(
            reverse(
                "corpus:page_modifier_modele_personnel",
                args=[self.modele_a.id],
            )
        )
        self.assertEqual(modification.status_code, 404)
        suppression = self.client.post(
            reverse(
                "corpus:page_supprimer_modele_personnel",
                args=[self.modele_a.id],
            )
        )
        self.assertEqual(suppression.status_code, 404)
        self.assertTrue(
            ModelePersonnelAvocat.objects.filter(id=self.modele_a.id).exists()
        )

    def test_modifier_et_supprimer_son_modele(self):
        self.client.force_login(self.user_a)
        self.client.post(
            reverse(
                "corpus:page_modifier_modele_personnel",
                args=[self.modele_a.id],
            ),
            {
                "titre": "Titre modifie",
                "type_acte": "conclusions",
                "texte": "Texte modifie.",
            },
        )
        self.modele_a.refresh_from_db()
        self.assertEqual(self.modele_a.titre, "Titre modifie")
        self.client.post(
            reverse(
                "corpus:page_supprimer_modele_personnel",
                args=[self.modele_a.id],
            )
        )
        self.assertFalse(
            ModelePersonnelAvocat.objects.filter(id=self.modele_a.id).exists()
        )

    def test_citoyen_sans_acces(self):
        user_citoyen = get_user_model().objects.create_user(
            email="citoyen@test.ma", password="motdepasse-test"
        )
        Citoyen.objects.create(
            utilisateur=user_citoyen, nom_complet="Citoyen Test"
        )
        self.client.force_login(user_citoyen)
        reponse = self.client.get(reverse("corpus:page_mes_modeles"))
        self.assertEqual(reponse.status_code, 403)

    def test_redacteur_genere_depuis_modele_personnel(self):
        ModeleActe.objects.create(
            type_acte="mise_en_demeure",
            texte_modele="Modele Mizane pour {nom}.",
            statut="actif",
        )
        self.client.force_login(self.user_a)
        page = self.client.get(reverse("corpus:page_redacteur"))
        self.assertContains(page, "Ma mise en demeure bail")
        reponse = self.client.post(
            reverse("corpus:page_redacteur"),
            {
                "modele": f"perso-{self.modele_a.id}",
                "nom": "Sara",
                "ville": "Agadir",
                "date": "",
                "objet": "",
            },
        )
        self.assertContains(reponse, "Mise en demeure de Sara a Agadir.")

    def test_migration_modele_a_controler_puis_activation(self):
        self.client.force_login(self.user_a)
        reponse = self.client.post(
            reverse("corpus:page_migration_modeles"),
            {
                "titre": "Modele importe",
                "type_acte": "requete",
                "texte": "",
                "fichier_modele": SimpleUploadedFile(
                    "modele.txt", b"Requete de {nom}."
                ),
                "en_tete_cabinet": SimpleUploadedFile(
                    "entete.pdf", b"%PDF-1.4\n%%EOF"
                ),
                "assistance": "oui",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        modele = ModelePersonnelAvocat.objects.get(titre="Modele importe")
        self.assertEqual(
            modele.statut_activation,
            ModelePersonnelAvocat.ACTIVATION_A_CONTROLER,
        )
        self.assertEqual(
            modele.source_migration,
            ModelePersonnelAvocat.SOURCE_ASSISTANCE,
        )
        page_redacteur = self.client.get(reverse("corpus:page_redacteur"))
        self.assertNotContains(page_redacteur, "Modele importe")
        activation = self.client.post(
            reverse("corpus:page_migration_modeles"),
            {"action": "activer", "modele_id": modele.id},
        )
        self.assertEqual(activation.status_code, 200)
        modele.refresh_from_db()
        self.assertEqual(
            modele.statut_activation, ModelePersonnelAvocat.ACTIVATION_ACTIF
        )
        page_redacteur = self.client.get(reverse("corpus:page_redacteur"))
        self.assertContains(page_redacteur, "Modele importe")

    def test_redacteur_sans_modele_personnel_d_un_autre(self):
        self.client.force_login(self.user_b)
        reponse = self.client.post(
            reverse("corpus:page_redacteur"),
            {
                "modele": f"perso-{self.modele_a.id}",
                "nom": "Sara",
                "ville": "Agadir",
            },
        )
        self.assertNotContains(reponse, "Mise en demeure de Sara")
