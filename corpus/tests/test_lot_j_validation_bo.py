"""Tests du Lot J : validation BO en plateforme (J1 a J4)."""

from datetime import date

from django.test import TestCase
from django.urls import reverse

from communs.constantes import (
    ARTICLE_EN_VIGUEUR,
    PALIER_2,
    ROLE_ADMIN,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
)
from comptes.models import Avocat, Utilisateur
from corpus.models import ArticleBO, Domaine, VeilleBO
from corpus.services_validation_bo import (
    lister_brouillons_a_valider,
    refuser_brouillon_bo,
    valider_brouillon_bo,
)
from corpus.services_veille import (
    NATURE_ABROGE,
    NATURE_AJOUTE,
    NATURE_MODIFIE,
    preparer_brouillon_veille,
    publier_mise_a_jour_bo,
)
from journal.models import JournalHorodate


class LotJValidationBoTests(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="travail-lot-j",
            nom="Travail",
        )
        self.article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="65-99",
            loi_nom="Code du travail",
            article_numero="53",
            texte_arabe="النص القديم للمادة 53",
            traduction_francaise="Ancien texte article 53",
            bo_numero="5210",
            bo_date=date(2004, 5, 6),
            statut=ARTICLE_EN_VIGUEUR,
        )

        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.j@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_CITOYEN,
        )

        self.user_avocat_non_verifie = Utilisateur.objects.create_user(
            email="avocat.nonverif.j@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        Avocat.objects.create(
            utilisateur=self.user_avocat_non_verifie,
            nom_complet="Me Non Verifie",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_2,
            justificatif_barreau_verifie=False,
            est_validateur_bo=True,
        )

        self.user_avocat_non_valid = Utilisateur.objects.create_user(
            email="avocat.nonvalid.j@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        Avocat.objects.create(
            utilisateur=self.user_avocat_non_valid,
            nom_complet="Me Non Validateur",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
            justificatif_barreau_verifie=True,
            est_validateur_bo=False,
        )

        self.user_validateur = Utilisateur.objects.create_user(
            email="validateur.bo.j@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        self.profil_validateur = Avocat.objects.create(
            utilisateur=self.user_validateur,
            nom_complet="Me Validateur BO",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_2,
            justificatif_barreau_verifie=True,
            est_validateur_bo=True,
        )

        self.user_admin = Utilisateur.objects.create_user(
            email="admin.bo.j@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_ADMIN,
        )

    def test_acces_refuse_service_et_pages_403(self):
        for user in (
            self.user_citoyen,
            self.user_avocat_non_verifie,
            self.user_avocat_non_valid,
        ):
            res_liste = lister_brouillons_a_valider(user)
            self.assertEqual(res_liste["statut"], "REFUSE")

            self.client.force_login(user)
            resp_liste = self.client.get(reverse("corpus:page_validation_bo"))
            self.assertEqual(resp_liste.status_code, 403)

            veille = preparer_brouillon_veille(
                domaine=self.domaine,
                article_existant=self.article,
                loi_numero="65-99",
                article_numero="53",
                bo_numero="7500",
                bo_date=date(2026, 11, 20),
                texte_arabe_nouveau="النص الجديد",
                nature=NATURE_MODIFIE,
            )
            resp_detail = self.client.get(
                reverse("corpus:page_validation_bo_detail", args=[veille.id])
            )
            self.assertEqual(resp_detail.status_code, 403)
            self.client.logout()

    def test_liste_brouillons_pour_validateur(self):
        v1 = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=self.article,
            loi_numero="65-99",
            article_numero="53",
            bo_numero="7501",
            bo_date=date(2026, 11, 18),
            texte_arabe_nouveau="Maj 1",
            nature=NATURE_MODIFIE,
        )
        v2 = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=None,
            loi_numero="65-99",
            article_numero="54",
            bo_numero="7502",
            bo_date=date(2026, 11, 19),
            texte_arabe_nouveau="Ajout 54",
            nature=NATURE_AJOUTE,
        )
        veille_publiee = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=self.article,
            loi_numero="65-99",
            article_numero="53",
            bo_numero="7499",
            bo_date=date(2026, 11, 10),
            texte_arabe_nouveau="Deja publie",
            nature=NATURE_MODIFIE,
        )
        veille_publiee.statut = "publie"
        veille_publiee.save(update_fields=["statut"])

        res = lister_brouillons_a_valider(self.user_validateur)
        self.assertEqual(res["statut"], "OK")
        ids = [b["id"] for b in res["brouillons"]]
        self.assertEqual(ids, [v2.id, v1.id])

        self.client.force_login(self.user_validateur)
        resp = self.client.get(reverse("corpus:page_validation_bo"))
        self.assertEqual(resp.status_code, 200)

    def test_validation_modifie_remplace_texte_et_cree_journal(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=self.article,
            loi_numero="65-99",
            article_numero="53",
            bo_numero="7510",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="النص المعدل للمادة 53",
            traduction_fr_nouvelle="Nouveau texte article 53",
            nature=NATURE_MODIFIE,
        )

        self.client.force_login(self.user_validateur)
        resp = self.client.post(
            reverse("corpus:page_validation_bo_detail", args=[veille.id]),
            data={"action": "valider"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "article remplace")

        veille.refresh_from_db()
        self.article.refresh_from_db()

        self.assertEqual(veille.statut, "publie")
        self.assertTrue(veille.avis_avocat_recu)
        self.assertEqual(veille.verificateur, self.user_validateur)
        self.assertEqual(self.article.texte_arabe, "النص المعدل للمادة 53")
        self.assertEqual(self.article.bo_numero, "7510")

        ligne_j = JournalHorodate.objects.filter(
            evenement=JournalHorodate.EVENEMENT_VALIDATION_BO_PLATEFORME,
            acteur=self.user_validateur,
        ).first()
        self.assertIsNotNone(ligne_j)
        self.assertEqual(ligne_j.details["veille_id"], veille.id)
        self.assertEqual(ligne_j.details["decision"], "validee")
        self.assertEqual(ligne_j.details["nature"], NATURE_MODIFIE)

    def test_validation_ajoute_cree_article(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=None,
            loi_numero="65-99",
            article_numero="55 bis",
            bo_numero="7511",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="نص المادة 55 مكرر",
            traduction_fr_nouvelle="Texte article 55 bis",
            nature=NATURE_AJOUTE,
        )

        res = valider_brouillon_bo(veille, self.user_validateur)
        self.assertEqual(res["statut"], "PUBLIE")
        self.assertTrue(
            ArticleBO.objects.filter(
                loi_numero="65-99",
                article_numero="55 bis",
                statut=ARTICLE_EN_VIGUEUR,
            ).exists()
        )

    def test_refus_avec_et_sans_motif(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=self.article,
            loi_numero="65-99",
            article_numero="53",
            bo_numero="7512",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="Texte non retenu",
            nature=NATURE_MODIFIE,
        )

        res_vide = refuser_brouillon_bo(veille, self.user_validateur, "   ")
        self.assertEqual(res_vide["statut"], "ERREUR")
        veille.refresh_from_db()
        self.assertNotEqual(veille.statut, "rejete")

        res_ok = refuser_brouillon_bo(
            veille, self.user_validateur, "Numero de BO incoherent"
        )
        self.assertEqual(res_ok["statut"], "REFUSEE")
        veille.refresh_from_db()
        self.article.refresh_from_db()
        self.assertEqual(veille.statut, "rejete")
        self.assertEqual(self.article.texte_arabe, "النص القديم للمادة 53")

        ligne_j = JournalHorodate.objects.filter(
            evenement=JournalHorodate.EVENEMENT_VALIDATION_BO_PLATEFORME,
            acteur=self.user_validateur,
        ).last()
        self.assertIsNotNone(ligne_j)
        self.assertEqual(ligne_j.details["decision"], "refusee")
        self.assertEqual(
            ligne_j.details["motif"], "Numero de BO incoherent"
        )

    def test_validation_veille_deja_publiee_refus_propre(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=self.article,
            loi_numero="65-99",
            article_numero="53",
            bo_numero="7513",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="Texte publie",
            nature=NATURE_MODIFIE,
            avis_avocat_recu=True,
        )
        premier = publier_mise_a_jour_bo(veille, self.user_admin, True)
        self.assertEqual(premier["statut"], "PUBLIE")

        second = valider_brouillon_bo(veille, self.user_validateur)
        self.assertEqual(second["statut"], "REFUSE")

    def test_voie_admin_inchangee_sans_validateur_bo(self):
        veille = preparer_brouillon_veille(
            domaine=self.domaine,
            article_existant=self.article,
            loi_numero="65-99",
            article_numero="53",
            bo_numero="7514",
            bo_date=date(2026, 11, 20),
            texte_arabe_nouveau="Publication admin classique",
            nature=NATURE_MODIFIE,
            avis_avocat_recu=True,
        )
        res = publier_mise_a_jour_bo(veille, self.user_admin, True)
        self.assertEqual(res["statut"], "PUBLIE")
        veille.refresh_from_db()
        self.assertEqual(veille.verificateur, self.user_admin)
