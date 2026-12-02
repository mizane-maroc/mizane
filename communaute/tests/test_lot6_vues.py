"""Tests Lot 6 : vues API communaute (SOS, Idees, Traducteur,
Bourse). Jeton API obligatoire, 400 sur entree invalide."""
import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from communaute.models import Idee
from comptes.models import Avocat, Citoyen, JetonAPI
from corpus.models import ArticleBO, Domaine

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"


def creer_utilisateur(email, role="citoyen"):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    if role == "citoyen":
        Citoyen.objects.create(
            utilisateur=utilisateur, nom_complet="Citoyen Test"
        )
    return utilisateur


def creer_avocat(email, verifie=True):
    utilisateur = creer_utilisateur(email, role="avocat")
    Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=2,
        justificatif_barreau_verifie=verifie,
    )
    return utilisateur


def jeton_pour(utilisateur):
    _, cle = JetonAPI.emettre(utilisateur, nom="test")
    return {"HTTP_AUTHORIZATION": "Token " + cle}


class SosVueTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")

    def test_sans_jeton_401(self):
        reponse = self.client.get(reverse("communaute:api_sos_urgence"))
        self.assertEqual(reponse.status_code, 401)

    def test_sos_cinq_fiches_verifiees(self):
        reponse = self.client.get(
            reverse("communaute:api_sos_urgence"),
            **jeton_pour(self.citoyen),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(len(donnees["fiches"]), 5)
        self.assertEqual(len(donnees["bandeau_urgence"]), 4)
        self.assertIn("avertissement", donnees)
        for fiche in donnees["fiches"]:
            self.assertEqual(len(fiche["reflexes"]), 3)
            self.assertNotIn("art.", fiche["carte_courte"].lower())
        self.assertIn(
            "dès la première heure",
            donnees["fiches"][0]["reflexes"][1],
        )


class IdeesVueTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")
        self.avocat = creer_avocat("avocat@example.ma")
        self.admin = creer_utilisateur("admin@example.ma", role="admin")
        self.domaine = Domaine.objects.create(
            slug="famille", nom="Famille"
        )

    def _poster_json(self, url, donnees, utilisateur):
        return self.client.post(
            url,
            data=json.dumps(donnees),
            content_type="application/json",
            **jeton_pour(utilisateur),
        )

    def test_soumettre_idee_201_recue(self):
        reponse = self._poster_json(
            reverse("communaute:api_soumettre_idee"),
            {
                "domaine_id": self.domaine.pk,
                "categorie": Idee.CATEGORIE_OUTIL_CALCUL,
                "description_texte": "Calculateur pension",
            },
            self.citoyen,
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["statut"], "RECUE")
        self.assertFalse(donnees["est_publique"])

    def test_soumettre_domaine_invalide_400(self):
        """Correction B6 : entree non numerique = 400, jamais 500."""
        reponse = self._poster_json(
            reverse("communaute:api_soumettre_idee"),
            {
                "domaine_id": "abc",
                "categorie": Idee.CATEGORIE_OUTIL_CALCUL,
                "description_texte": "Idee",
            },
            self.citoyen,
        )
        self.assertEqual(reponse.status_code, 400)

    def test_soumettre_domaine_introuvable_404(self):
        reponse = self._poster_json(
            reverse("communaute:api_soumettre_idee"),
            {
                "domaine_id": 99999,
                "categorie": Idee.CATEGORIE_OUTIL_CALCUL,
                "description_texte": "Idee",
            },
            self.citoyen,
        )
        self.assertEqual(reponse.status_code, 404)

    def test_mur_anonymise_et_separe(self):
        idee = Idee.objects.create(
            auteur=self.citoyen,
            texte_original="Idee publique",
            categorie=Idee.CATEGORIE_OUTIL_CALCUL,
            domaine=self.domaine,
            statut=Idee.STATUT_PUBLIEE,
            titre_court="Idee publique",
        )
        reponse = self.client.get(
            reverse("communaute:api_mur_idees"),
            **jeton_pour(self.citoyen),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["mur"], "citoyens")
        self.assertEqual(len(donnees["idees"]), 1)
        self.assertNotIn("auteur", donnees["idees"][0])
        reponse_avocat = self.client.get(
            reverse("communaute:api_mur_idees"),
            **jeton_pour(self.avocat),
        )
        donnees_avocat = json.loads(reponse_avocat.content)
        self.assertEqual(donnees_avocat["mur"], "avocats")
        self.assertEqual(len(donnees_avocat["idees"]), 0)

    def test_voter_idee(self):
        idee = Idee.objects.create(
            auteur=self.citoyen,
            texte_original="Idee publique",
            categorie=Idee.CATEGORIE_OUTIL_CALCUL,
            domaine=self.domaine,
            statut=Idee.STATUT_PUBLIEE,
            titre_court="Idee publique",
        )
        autre = creer_utilisateur("autre@example.ma")
        reponse = self.client.post(
            reverse(
                "communaute:api_voter_idee", args=[idee.pk]
            ),
            **jeton_pour(autre),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["statut"], "VOTE_ENREGISTRE")

    def test_publier_idee_admin_seulement(self):
        idee = Idee.objects.create(
            auteur=self.citoyen,
            texte_original="Idee privee",
            categorie=Idee.CATEGORIE_OUTIL_CALCUL,
            domaine=self.domaine,
        )
        url = reverse(
            "communaute:api_admin_publier_idee", args=[idee.pk]
        )
        reponse = self._poster_json(
            url, {"titre_court_public": "Titre"}, self.citoyen
        )
        self.assertEqual(reponse.status_code, 403)
        reponse = self._poster_json(
            url, {"titre_court_public": "Titre"}, self.admin
        )
        self.assertEqual(reponse.status_code, 200)
        idee.refresh_from_db()
        self.assertEqual(idee.statut, Idee.STATUT_PUBLIEE)


class TraducteurVueTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")

    def test_traducteur_rouge_et_mention(self):
        reponse = self.client.post(
            reverse("communaute:api_traducteur_clauses"),
            data=json.dumps(
                {"texte": "Je signe ce reçu pour solde de tout compte"}
            ),
            content_type="application/json",
            **jeton_pour(self.citoyen),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["feu"], "ROUGE")
        self.assertIn("mention_obligatoire", donnees)

    def test_traducteur_texte_vide_400(self):
        reponse = self.client.post(
            reverse("communaute:api_traducteur_clauses"),
            data=json.dumps({"texte": "   "}),
            content_type="application/json",
            **jeton_pour(self.citoyen),
        )
        self.assertEqual(reponse.status_code, 400)


class BourseVueTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")
        self.avocat = creer_avocat("avocat@example.ma")
        self.admin = creer_utilisateur("admin@example.ma", role="admin")
        self.domaine = Domaine.objects.create(
            slug="famille", nom="Famille"
        )
        self.article = ArticleBO.objects.create(
            loi_numero="Loi 70-03",
            article_numero="128",
            bo_numero="BO 5184",
        )

    def _poster_json(self, url, donnees, utilisateur):
        return self.client.post(
            url,
            data=json.dumps(donnees),
            content_type="application/json",
            **jeton_pour(utilisateur),
        )

    def test_bourse_citoyen_refuse_403(self):
        reponse = self.client.get(
            reverse("communaute:api_bourse_avocats"),
            **jeton_pour(self.citoyen),
        )
        self.assertEqual(reponse.status_code, 403)

    def test_bourse_publier_et_lire(self):
        reponse = self._poster_json(
            reverse("communaute:api_bourse_avocats"),
            {
                "domaine_id": self.domaine.pk,
                "article_bo_id": self.article.pk,
                "juridiction": "TPI Casablanca",
                "titre": "Pratique",
                "contenu": "Note.",
            },
            self.avocat,
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["statut"], "PUBLIEE")
        reponse = self.client.get(
            reverse("communaute:api_bourse_avocats"),
            **jeton_pour(self.avocat),
        )
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["total"], 1)
        self.assertIn(
            "Maître Avocat Test",
            donnees["notes"][0]["auteur_visible_membres_uniquement"],
        )

    def test_bourse_domaine_invalide_400(self):
        reponse = self._poster_json(
            reverse("communaute:api_bourse_avocats"),
            {
                "domaine_id": "huit",
                "titre": "Titre",
                "contenu": "Contenu",
            },
            self.avocat,
        )
        self.assertEqual(reponse.status_code, 400)
