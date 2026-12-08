"""Tests de la liste publique des avocats (critere 4.7.8).

La liste est neutre : tri alphabetique fixe, seuls les avocats
dont le justificatif d'inscription au barreau est verifie sont
listes, aucun classement ni mise en avant, filtre optionnel par
specialite. Route publique, sans authentification.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.models import Avocat, Specialite

Utilisateur = get_user_model()

MOTS_INTERDITS = (
    "recommande",
    "recommand",
    "موصى",
    "sponsor",
    "sponsorise",
    "promoted",
    "premium",
    "mis en avant",
)

CHAMPS_DE_CLASSEMENT_INTERDITS = {
    "rank",
    "ranking",
    "is_recommended",
    "recommended",
    "is_paid",
    "boost",
    "mis_en_avant",
}


def creer_avocat(email, nom, verifie=True, specialites=()):
    utilisateur = Utilisateur(email=email, role="avocat")
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    avocat = Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet=nom,
        ville="Casablanca",
        barreau="Casablanca",
        justificatif_barreau_verifie=verifie,
    )
    for specialite in specialites:
        avocat.specialites.add(specialite)
    return avocat


class ListeAvocatsTests(TestCase):
    def setUp(self):
        self.famille = Specialite.objects.create(nom="famille")
        self.travail = Specialite.objects.create(nom="travail")
        creer_avocat(
            "zahra@example.com",
            "Zahra Bennis",
            specialites=[self.travail, self.famille],
        )
        creer_avocat(
            "ahmed@example.com",
            "Ahmed Alaoui",
            specialites=[self.famille],
        )
        creer_avocat(
            "karim@example.com",
            "Karim Mansouri",
            specialites=[self.travail],
        )
        creer_avocat(
            "nonverifie@example.com",
            "Yasmine Non Verifiee",
            verifie=False,
        )

    def test_reponse_200_json_sans_authentification(self):
        reponse = self.client.get(reverse("avocats:liste_avocats"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/json")
        donnees = reponse.json()
        self.assertIn("avocats", donnees)
        for ligne in donnees["avocats"]:
            self.assertEqual(
                set(ligne.keys()),
                {
                    "nom_complet",
                    "ville",
                    "barreau",
                    "habitue_dossiers_mre",
                    "verifie",
                    "mode_test",
                    "specialites",
                },
            )

    def test_tri_alphabetique_fixe_et_specialites_triees(self):
        reponse = self.client.get(reverse("avocats:liste_avocats"))
        noms = [
            ligne["nom_complet"]
            for ligne in reponse.json()["avocats"]
        ]
        self.assertEqual(
            noms, ["Ahmed Alaoui", "Karim Mansouri", "Zahra Bennis"]
        )
        self.assertEqual(noms, sorted(noms))
        premiere = reponse.json()["avocats"][0]
        self.assertEqual(
            premiere["specialites"], ["famille"]
        )
        derniere = reponse.json()["avocats"][2]
        self.assertEqual(
            derniere["specialites"], ["famille", "travail"]
        )

    def test_aucun_mot_interdit_dans_la_reponse(self):
        reponse = self.client.get(reverse("avocats:liste_avocats"))
        corps = reponse.content.decode("utf-8").lower()
        for mot in MOTS_INTERDITS:
            self.assertNotIn(mot, corps)

    def test_modele_avocat_sans_champ_de_classement(self):
        champs = {champ.name for champ in Avocat._meta.get_fields()}
        self.assertFalse(CHAMPS_DE_CLASSEMENT_INTERDITS & champs)

    def test_avocat_non_verifie_absent_de_la_liste(self):
        reponse = self.client.get(reverse("avocats:liste_avocats"))
        noms = [
            ligne["nom_complet"]
            for ligne in reponse.json()["avocats"]
        ]
        self.assertNotIn("Yasmine Non Verifiee", noms)
        self.assertEqual(len(noms), 3)

    def test_filtre_par_specialite_exacte(self):
        url = reverse("avocats:liste_avocats")
        reponse = self.client.get(url, {"specialite": "famille"})
        noms = [
            ligne["nom_complet"]
            for ligne in reponse.json()["avocats"]
        ]
        self.assertEqual(noms, ["Ahmed Alaoui", "Zahra Bennis"])
        reponse = self.client.get(url, {"specialite": "travail"})
        noms = [
            ligne["nom_complet"]
            for ligne in reponse.json()["avocats"]
        ]
        self.assertEqual(noms, ["Karim Mansouri", "Zahra Bennis"])
        reponse = self.client.get(url, {"specialite": "inexistante"})
        self.assertEqual(reponse.json()["avocats"], [])


class PageAvocatsTests(TestCase):
    """Page HTML : les 10 familles de pratique dans le filtre, etat vide clair."""

    def test_page_affiche_les_dix_specialites(self):
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        for code, _nom in [
            ("famille", ""),
            ("penal", ""),
            ("affaires", ""),
            ("travail", ""),
            ("immobilier", ""),
            ("civil_assurances", ""),
            ("administratif_fiscal", ""),
            ("etrangers", ""),
            ("propriete_intellectuelle", ""),
            ("arbitrage_mediation", ""),
        ]:
            self.assertIn('value="%s"' % code, contenu)

    @override_settings(MIZANE_ACCES_OUVERT=False)
    def test_page_vide_explique_le_pilote(self):
        reponse = self.client.get(reverse("avocats:page_avocats"))
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn(
            "Aucun avocat partenaire n'est encore inscrit dans cet annuaire.",
            contenu,
        )
        self.assertIn("arrivent avec le pilote", contenu)
        self.assertIn("passeport de preuves", contenu)

    def test_page_filtre_specialite_et_etat_vide_filtre(self):
        famille = Specialite.objects.create(nom="famille")
        creer_avocat(
            "zahra@example.com", "Zahra Bennis", specialites=[famille]
        )
        url = reverse("avocats:page_avocats")
        reponse = self.client.get(url, {"specialite": "famille"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Zahra Bennis")
        reponse = self.client.get(url, {"specialite": "travail"})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aucun avocat trouvé pour ces critères.")
        self.assertContains(reponse, "Voir tous les avocats")
