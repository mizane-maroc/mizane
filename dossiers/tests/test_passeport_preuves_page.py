"""Tests de la page Passeport de preuves en parcours guide.

Chaque action doit produire un effet visible : creation confirmee et
affichee dans la liste, fait visible dans la chronologie, dossier
prepare affiche. Un clic sans effet visible est un bug.
"""
from django.test import TestCase
from django.urls import reverse

from dossiers.models_passeport_preuves import FaitChronologique, PasseportPreuves
from dossiers.tests.test_lot6_vues_passeport import creer_citoyen


class PasseportPreuvesPageTests(TestCase):
    def setUp(self):
        self.citoyen = creer_citoyen()
        self.client.force_login(self.citoyen.utilisateur)
        self.url = reverse("dossiers:page_passeport_preuves")

    def _creer(self, titre="Mon passeport de preuves", domaine_id=""):
        donnees = {
            "action": "creer",
            "titre": titre,
            "type_situation": "situation",
        }
        if domaine_id:
            donnees["domaine_id"] = domaine_id
        return self.client.post(self.url, donnees, follow=True)

    def test_creer_redirige_et_affiche_la_liste(self):
        reponse = self._creer()
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Mon passeport de preuves")
        self.assertContains(reponse, "Mes passeports")
        self.assertContains(reponse, "Tu as 1 passeport")
        self.assertContains(reponse, "Ouvert")
        self.assertEqual(
            PasseportPreuves.objects.filter(citoyen=self.citoyen).count(), 1
        )

    def test_deuxieme_creation_visible_dans_la_liste(self):
        # Cas exact de la video de Moulay : meme titre, autre domaine.
        # Avant la correction, la page apres le 2e clic etait identique
        # a la premiere : meme titre, meme statut, rien de visible.
        from corpus.models import Domaine

        domaine_animaux = Domaine.objects.create(
            nom="Animaux Errants ZZ", slug="animaux-errants-zz"
        )
        domaine_bail = Domaine.objects.create(
            nom="Bail Location ZZ", slug="bail-location-zz"
        )
        self._creer(domaine_id=str(domaine_animaux.pk))
        reponse = self._creer(domaine_id=str(domaine_bail.pk))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            PasseportPreuves.objects.filter(citoyen=self.citoyen).count(), 2
        )
        self.assertContains(reponse, "Tu as maintenant 2 passeports")
        self.assertContains(reponse, "Animaux Errants")
        self.assertContains(reponse, "Bail Location")
        # Les deux passeports sont ouvrables depuis la liste.
        self.assertContains(reponse, "?passeport=")

    def test_ouvrir_ancien_passeport_depuis_la_liste(self):
        self._creer(titre="Premier")
        deuxieme = PasseportPreuves.objects.filter(citoyen=self.citoyen).first()
        self._creer(titre="Deuxieme")
        reponse = self.client.get(self.url, {"passeport": deuxieme.pk})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Premier")
        self.assertContains(reponse, "Deuxieme")

    def test_fait_date_jj_mm_aaaa_visible_dans_chronologie(self):
        self._creer()
        passeport = PasseportPreuves.objects.filter(citoyen=self.citoyen).first()
        reponse = self.client.post(
            self.url,
            {
                "action": "fait",
                "passeport_id": str(passeport.pk),
                "date_fait": "01/12/2026",
                "intitule": "Premier fait",
                "description": "Test",
            },
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            FaitChronologique.objects.filter(passeport=passeport).count(), 1
        )
        self.assertContains(reponse, "Premier fait")
        self.assertContains(reponse, "Fait ajouté")

    def test_fait_date_invalide_message_clair(self):
        self._creer()
        passeport = PasseportPreuves.objects.filter(citoyen=self.citoyen).first()
        reponse = self.client.post(
            self.url,
            {
                "action": "fait",
                "passeport_id": str(passeport.pk),
                "date_fait": "nimporte quoi",
                "intitule": "Fait rate",
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "jj/mm/aaaa")
        self.assertEqual(
            FaitChronologique.objects.filter(passeport=passeport).count(), 0
        )

    def test_dossier_prepare_visible(self):
        self._creer()
        passeport = PasseportPreuves.objects.filter(citoyen=self.citoyen).first()
        reponse = self.client.post(
            self.url,
            {"action": "dossier", "passeport_id": str(passeport.pk)},
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Dossier préparé")
        passeport.refresh_from_db()
        self.assertIsNotNone(passeport.dossier_f8_id)

    def test_champ_date_affiche_jj_mm_aaaa(self):
        self._creer()
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, 'placeholder="jj/mm/aaaa"')
        self.assertNotContains(reponse, 'type="date"')

    def test_creer_atterrit_sur_etape_suivante(self):
        reponse = self.client.post(
            self.url,
            {"action": "creer", "titre": "Ancres", "type_situation": "situation"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("#etape-2", reponse["Location"])

    def test_fait_atterrit_sur_etape_suivante(self):
        self._creer()
        passeport = PasseportPreuves.objects.filter(citoyen=self.citoyen).first()
        reponse = self.client.post(
            self.url,
            {
                "action": "fait",
                "passeport_id": str(passeport.pk),
                "date_fait": "02/12/2026",
                "intitule": "Fait ancre",
            },
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertIn("#etape-3", reponse["Location"])

    def test_dossier_atterrit_sur_resultat_avec_prochaines_actions(self):
        self._creer()
        passeport = PasseportPreuves.objects.filter(citoyen=self.citoyen).first()
        reponse = self.client.post(
            self.url,
            {"action": "dossier", "passeport_id": str(passeport.pk)},
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Dossier prêt")
        self.assertContains(reponse, "Trouver un avocat")
        self.assertContains(reponse, "Créer un autre passeport")
        self.assertContains(reponse, "Continuer : ajouter un fait")
        self.assertContains(reponse, "Étape 4 sur 4")


class CorrectionsLiveTests(TestCase):
    """Corrections apres le test citoyen complet sur le live (2026-12-07)."""

    def setUp(self):
        self.citoyen = creer_citoyen()
        self.client.force_login(self.citoyen.utilisateur)
        self.url = reverse("dossiers:page_passeport_preuves")

    def _creer_passeport(self):
        self.client.post(
            self.url,
            {"action": "creer", "titre": "AUTOSTOGER", "type_situation": "situation"},
            follow=True,
        )
        return PasseportPreuves.objects.filter(citoyen=self.citoyen).first()

    def test_categories_generales_dans_le_select(self):
        from dossiers.models import Coffre, Piece

        passeport = self._creer_passeport()
        self.client.post(
            self.url,
            {
                "action": "fait",
                "passeport_id": str(passeport.pk),
                "date_fait": "31/03/2023",
                "intitule": "Faux PV AGE",
            },
            follow=True,
        )
        coffre = Coffre.objects.create(citoyen=self.citoyen)
        Piece.objects.create(
            coffre=coffre,
            nom_fichier="statuts.pdf",
            nature="Statuts",
            source=Piece.SOURCE_COFFRE,
        )
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        self.assertIn('value="statuts_societe"', contenu)
        self.assertIn("Statuts de la société", contenu)
        self.assertIn('value="pv_assemblee"', contenu)
        self.assertIn("Procès-verbal d&#x27;assemblée", contenu)
        self.assertIn('value="documents_societe"', contenu)
        self.assertIn('value="facture"', contenu)

    def test_rattacher_piece_statuts_societe_libelle_cartographie(self):
        from dossiers.models import Coffre, Piece

        passeport = self._creer_passeport()
        reponse = self.client.post(
            self.url,
            {
                "action": "fait",
                "passeport_id": str(passeport.pk),
                "date_fait": "31/03/2023",
                "intitule": "Faux PV AGE",
            },
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        fait = FaitChronologique.objects.filter(passeport=passeport).first()
        coffre = Coffre.objects.create(citoyen=self.citoyen)
        piece = Piece.objects.create(
            coffre=coffre,
            nom_fichier="statuts.pdf",
            nature="Statuts",
            source=Piece.SOURCE_COFFRE,
        )
        reponse = self.client.post(
            self.url,
            {
                "action": "rattacher",
                "passeport_id": str(passeport.pk),
                "fait_id": str(fait.pk),
                "piece_id": str(piece.pk),
                "code_categorie": "statuts_societe",
            },
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Pièce rattachée au fait.")
        self.assertContains(reponse, "Statuts de la société")

    def test_date_chronologie_localisee_fr_et_en(self):
        passeport = self._creer_passeport()
        self.client.post(
            self.url,
            {
                "action": "fait",
                "passeport_id": str(passeport.pk),
                "date_fait": "31/03/2023",
                "intitule": "Faux PV AGE",
            },
            follow=True,
        )
        reponse = self.client.get(self.url, {"langue": "fr"})
        self.assertContains(reponse, "31/03/2023")
        self.assertNotContains(reponse, "March 31, 2023")
        reponse = self.client.get(self.url, {"langue": "en"})
        self.assertContains(reponse, "03/31/2023")

    def test_dossier_prepare_passe_le_statut_a_pret(self):
        passeport = self._creer_passeport()
        self.assertEqual(passeport.statut, "brouillon")
        reponse = self.client.post(
            self.url,
            {"action": "dossier", "passeport_id": str(passeport.pk)},
            follow=True,
        )
        self.assertEqual(reponse.status_code, 200)
        passeport.refresh_from_db()
        self.assertEqual(passeport.statut, "pret")
        self.assertContains(reponse, "Prêt")
