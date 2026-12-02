"""Tests chantier 1 : fetch BO reel (sgg.gov.ma) sans publication.

Tout appel HTTP est simule par mock : aucun test ne touche le
reseau. Gardes verifiees : repli HTTPS vers HTTP, validation
PDF (%PDF, taille, content-type), brouillons au statut
"detecte" seulement, aucune publication, corpus inchange.
"""
import os
import tempfile
from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from corpus.models import ArticleBO, Domaine, VeilleBO
from corpus.models_veille import ArchiveArticleBO, NotificationVeilleBO
from corpus.services_veille import (
    bo_deja_connu,
    construire_url_bo_pdf,
    construire_urls_bo_pdf,
    extraire_articles_bo_pdf,
    lister_bo_connus,
    proposer_brouillons_bo,
    telecharger_bo_pdf,
)

PDF_VALIDE = b"%PDF-1.7\ncontenu de test\n%%EOF\n"
PDF_INVALIDE = b"<!DOCTYPE html><html>pas un pdf</html>"


class ReponseFausse:
    """Reponse HTTP simulee (contexte, statut, contenu, en-tetes)."""

    def __init__(self, contenu, type_contenu="application/pdf",
                 statut=200):
        self._contenu = contenu
        self.status = statut
        if type_contenu is None:
            self.headers = {}
        else:
            self.headers = {"Content-Type": type_contenu}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, nombre=-1):
        if nombre is None or nombre < 0:
            return self._contenu
        return self._contenu[:nombre]


class ConstruireUrlsBoTests(TestCase):
    def test_url_arabe_recente(self):
        url = construire_url_bo_pdf("7536", 2026)
        self.assertEqual(
            url,
            "https://www.sgg.gov.ma/BO/AR/3111/2026/BO_7536_Ar.pdf",
        )

    def test_url_arabe_ancienne(self):
        url = construire_url_bo_pdf("5210", 2004)
        self.assertEqual(
            url,
            "https://www.sgg.gov.ma/BO/bo_ar/2004/BO_5210_Ar.pdf",
        )

    def test_url_francaise(self):
        url = construire_url_bo_pdf("7500", 2026, langue="fr")
        self.assertEqual(
            url,
            "https://www.sgg.gov.ma/BO/FR/2873/2026/BO_7500_Fr.pdf",
        )

    def test_liste_https_puis_http(self):
        urls = construire_urls_bo_pdf("7536", 2026)
        self.assertEqual(len(urls), 2)
        self.assertTrue(urls[0].startswith("https://"))
        self.assertTrue(urls[1].startswith("http://"))
        self.assertEqual(
            urls[0][8:], urls[1][7:]
        )

    def test_hote_exact_sgg(self):
        for url in construire_urls_bo_pdf("7536", 2026):
            self.assertIn("://www.sgg.gov.ma/BO/", url)

    def test_numero_avec_espaces_nettoye(self):
        url = construire_url_bo_pdf(" 7536 ", 2026)
        self.assertIn("BO_7536_Ar.pdf", url)

    def test_langue_inconnue_refusee(self):
        with self.assertRaises(ValueError):
            construire_urls_bo_pdf("7536", 2026, langue="en")

    def test_numero_vide_refuse(self):
        with self.assertRaises(ValueError):
            construire_urls_bo_pdf("   ", 2026)


class TelechargerBoPdfTests(TestCase):
    def setUp(self):
        self.dossier_tmp = tempfile.TemporaryDirectory()
        self.dossier = self.dossier_tmp.name

    def tearDown(self):
        self.dossier_tmp.cleanup()

    def test_succes_https(self):
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.return_value = ReponseFausse(PDF_VALIDE)
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "TELECHARGE")
        self.assertEqual(resultat["protocole"], "https")
        self.assertTrue(
            resultat["url_utilisee"].startswith("https://")
        )
        self.assertEqual(
            resultat["taille_octets"], len(PDF_VALIDE)
        )
        chemin = os.path.join(self.dossier, "bo-7537-ar.pdf")
        self.assertTrue(os.path.isfile(chemin))
        with open(chemin, "rb") as fichier:
            self.assertTrue(fichier.read().startswith(b"%PDF"))
        self.assertEqual(ouvrir.call_count, 1)

    def test_repli_https_vers_http(self):
        from urllib.error import URLError

        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.side_effect = [
                URLError("connexion fermee sans reponse"),
                ReponseFausse(PDF_VALIDE),
            ]
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "TELECHARGE")
        self.assertEqual(resultat["protocole"], "http")
        self.assertTrue(
            resultat["url_utilisee"].startswith("http://")
        )
        self.assertEqual(len(resultat["erreurs"]), 1)
        self.assertIn("https", resultat["erreurs"][0])
        self.assertEqual(ouvrir.call_count, 2)

    def test_echec_double_sans_exception(self):
        from urllib.error import URLError

        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.side_effect = URLError("connexion fermee")
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "ECHEC")
        self.assertEqual(resultat["chemin"], None)
        self.assertEqual(len(resultat["erreurs"]), 2)
        self.assertFalse(
            os.path.isfile(
                os.path.join(self.dossier, "bo-7537-ar.pdf")
            )
        )

    def test_contenu_non_pdf_rejete(self):
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.return_value = ReponseFausse(
                PDF_INVALIDE, type_contenu="text/html"
            )
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "ECHEC")
        self.assertFalse(
            os.path.isfile(
                os.path.join(self.dossier, "bo-7537-ar.pdf")
            )
        )

    def test_content_type_absent_mais_en_tete_pdf_ok(self):
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.return_value = ReponseFausse(
                PDF_VALIDE, type_contenu=None
            )
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "TELECHARGE")

    def test_content_type_html_malgre_en_tete_pdf_rejete(self):
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.return_value = ReponseFausse(
                PDF_VALIDE, type_contenu="text/html"
            )
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "ECHEC")

    def test_statut_404_rejete(self):
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.return_value = ReponseFausse(
                PDF_VALIDE, statut=404
            )
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "ECHEC")

    def test_deja_present_sans_appel_http(self):
        chemin = os.path.join(self.dossier, "bo-7537-ar.pdf")
        with open(chemin, "wb") as fichier:
            fichier.write(PDF_VALIDE)
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.side_effect = AssertionError(
                "aucun appel HTTP attendu"
            )
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "DEJA_PRESENT")
        self.assertEqual(ouvrir.call_count, 0)

    def test_fichier_local_corrompu_retelecharge(self):
        chemin = os.path.join(self.dossier, "bo-7537-ar.pdf")
        with open(chemin, "wb") as fichier:
            fichier.write(b"pas un pdf")
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.return_value = ReponseFausse(PDF_VALIDE)
            resultat = telecharger_bo_pdf(
                "7537", 2026, dossier=self.dossier
            )
        self.assertEqual(resultat["statut"], "TELECHARGE")
        with open(chemin, "rb") as fichier:
            self.assertTrue(fichier.read().startswith(b"%PDF"))


class BoDejaConnuTests(TestCase):
    def setUp(self):
        self.dossier_tmp = tempfile.TemporaryDirectory()
        self.dossier = self.dossier_tmp.name
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="texte ancien",
            bo_numero="BO 7485",
            bo_date=date(2026, 8, 23),
            date_verification=date(2026, 8, 23),
        )

    def tearDown(self):
        self.dossier_tmp.cleanup()

    def test_lister_bo_connus_fichiers(self):
        for nom in ("bo-7536-ar.pdf", "bo-2404-bis-ar.pdf",
                    "bo-7500-fr.pdf"):
            with open(os.path.join(self.dossier, nom), "wb") as f:
                f.write(PDF_VALIDE)
        connus = lister_bo_connus(self.dossier)
        self.assertEqual(connus, {"7536", "2404-bis", "7500"})

    def test_deja_connu_par_fichier(self):
        with open(
            os.path.join(self.dossier, "bo-7536-ar.pdf"), "wb"
        ) as f:
            f.write(PDF_VALIDE)
        self.assertTrue(bo_deja_connu("7536", self.dossier))

    def test_deja_connu_par_corpus(self):
        self.assertTrue(bo_deja_connu("7485", self.dossier))
        self.assertTrue(bo_deja_connu("BO 7485", self.dossier))

    def test_inconnu(self):
        self.assertFalse(bo_deja_connu("9999", self.dossier))


class ExtraireArticlesBoPdfTests(TestCase):
    def test_extraction_pdf_reel(self):
        from reportlab.pdfgen import canvas

        chemin = os.path.join(
            tempfile.gettempdir(), "bo-test-extraction.pdf"
        )
        try:
            toile = canvas.Canvas(chemin)
            toile.drawString(72, 750, "Loi 58-25")
            toile.drawString(72, 730, "Article 30")
            toile.drawString(
                72, 710, "Texte de l article trente."
            )
            toile.drawString(72, 690, "Article 31")
            toile.drawString(
                72, 670, "Texte de l article trente et un."
            )
            toile.save()
            articles = extraire_articles_bo_pdf(chemin)
        finally:
            if os.path.isfile(chemin):
                os.remove(chemin)
        self.assertEqual(len(articles), 2)
        self.assertEqual(articles[0]["article_numero"], "30")
        self.assertEqual(articles[0]["loi_numero"], "Loi 58-25")
        self.assertIn("trente", articles[0]["texte"])
        self.assertEqual(articles[1]["article_numero"], "31")

    def test_extraction_fichier_absent(self):
        self.assertEqual(
            extraire_articles_bo_pdf("/chemin/inexistant.pdf"),
            [],
        )


class ProposerBrouillonsTests(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.article30 = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="texte ancien 30",
            bo_numero="BO 7485",
            bo_date=date(2026, 8, 23),
            date_verification=date(2026, 8, 23),
        )
        self.article32 = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="32",
            texte_arabe="texte ancien 32",
            bo_numero="BO 7485",
            bo_date=date(2026, 8, 23),
            date_verification=date(2026, 8, 23),
        )

    def test_brouillons_modifie_ajoute_abroge(self):
        avant = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "30",
                "texte": "texte ancien 30",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "32",
                "texte": "texte ancien 32",
            },
        ]
        nouveaux = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "30",
                "texte": "texte nouveau 30",
                "traduction_fr": "Nouveau texte 30.",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "31",
                "texte": "texte nouveau 31",
                "traduction_fr": "",
            },
            {
                "loi_numero": "",
                "article_numero": "99",
                "texte": "texte sans loi",
                "traduction_fr": "",
            },
        ]
        resultat = proposer_brouillons_bo(
            self.domaine,
            "7537",
            date(2026, 11, 18),
            nouveaux,
            articles_avant=avant,
        )
        self.assertEqual(resultat["ajoutes"], 2)
        self.assertEqual(resultat["modifies"], 1)
        self.assertEqual(resultat["abroges"], 1)
        self.assertEqual(len(resultat["ignores_sans_loi"]), 1)
        self.assertEqual(len(resultat["brouillons"]), 3)
        natures = sorted(
            b.nature_changement for b in resultat["brouillons"]
        )
        self.assertEqual(natures, ["ABROGE", "AJOUTE", "MODIFIE"])
        for brouillon in resultat["brouillons"]:
            self.assertEqual(brouillon.statut, "detecte")
        self.assertEqual(
            VeilleBO.objects.filter(statut="publie").count(), 0
        )
        self.article30.refresh_from_db()
        self.assertEqual(self.article30.texte_arabe, "texte ancien 30")
        self.article32.refresh_from_db()
        self.assertEqual(self.article32.texte_arabe, "texte ancien 32")

    def test_articles_avant_par_defaut_corpus(self):
        nouveaux = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "30",
                "texte": "texte nouveau 30",
                "traduction_fr": "",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "32",
                "texte": "texte ancien 32",
                "traduction_fr": "",
            },
        ]
        resultat = proposer_brouillons_bo(
            self.domaine,
            "7537",
            date(2026, 11, 18),
            nouveaux,
        )
        self.assertEqual(len(resultat["brouillons"]), 1)
        self.assertEqual(
            resultat["brouillons"][0].nature_changement, "MODIFIE"
        )
        self.assertEqual(
            resultat["brouillons"][0].article, self.article30
        )


class WatchBoTelechargerTests(TestCase):
    def setUp(self):
        self.dossier_tmp = tempfile.TemporaryDirectory()
        self.dossier = self.dossier_tmp.name
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.article30 = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="texte ancien 30",
            bo_numero="BO 7485",
            bo_date=date(2026, 8, 23),
            date_verification=date(2025, 1, 1),
        )

    def tearDown(self):
        self.dossier_tmp.cleanup()

    def _appeler(self, **kwargs):
        sortie = StringIO()
        parametres = {
            "telecharger": True,
            "bo_numeros": ["7537"],
            "annee": 2026,
            "langue": "ar",
            "dossier_bo": self.dossier,
            "delai": 30,
            "jours": 180,
        }
        parametres.update(kwargs)
        call_command("watch_bo", stdout=sortie, **parametres)
        return sortie.getvalue()

    def test_telecharger_cree_brouillon_sans_publier(self):
        articles_extraits = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "30",
                "texte": "texte nouveau 30",
                "traduction_fr": "",
            }
        ]
        with patch("urllib.request.urlopen") as ouvrir, patch(
            "corpus.management.commands.watch_bo"
            ".extraire_articles_bo_pdf",
            return_value=articles_extraits,
        ):
            ouvrir.return_value = ReponseFausse(PDF_VALIDE)
            texte = self._appeler()
        self.assertIn("telecharge", texte)
        self.assertIn("1 brouillon(s)", texte)
        self.assertIn("0 publication", texte)
        self.assertTrue(
            os.path.isfile(
                os.path.join(self.dossier, "bo-7537-ar.pdf")
            )
        )
        self.assertEqual(VeilleBO.objects.count(), 1)
        brouillon = VeilleBO.objects.first()
        self.assertEqual(brouillon.statut, "detecte")
        self.assertEqual(brouillon.nature_changement, "MODIFIE")
        self.article30.refresh_from_db()
        self.assertEqual(self.article30.texte_arabe, "texte ancien 30")
        self.assertEqual(ArchiveArticleBO.objects.count(), 0)
        self.assertEqual(NotificationVeilleBO.objects.count(), 0)

    def test_telecharger_sans_numeros_ne_telecharge_rien(self):
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.side_effect = AssertionError(
                "aucun appel HTTP attendu"
            )
            texte = self._appeler(bo_numeros=None)
        self.assertIn("sans numero de BO", texte)
        self.assertEqual(VeilleBO.objects.count(), 0)
        self.assertEqual(ouvrir.call_count, 0)

    def test_telecharger_deja_connu_ignore(self):
        chemin = os.path.join(self.dossier, "bo-7537-ar.pdf")
        with open(chemin, "wb") as fichier:
            fichier.write(PDF_VALIDE)
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.side_effect = AssertionError(
                "aucun appel HTTP attendu"
            )
            texte = self._appeler()
        self.assertIn("deja connu", texte)
        self.assertIn("0 echec(s)", texte)
        self.assertEqual(VeilleBO.objects.count(), 0)
        self.assertEqual(ouvrir.call_count, 0)

    def test_telecharger_echec_reseau(self):
        from urllib.error import URLError

        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.side_effect = URLError("connexion fermee")
            texte = self._appeler()
        self.assertIn("echec du telechargement", texte)
        self.assertIn("0 publication", texte)
        self.assertEqual(VeilleBO.objects.count(), 0)
        self.assertFalse(
            os.path.isfile(
                os.path.join(self.dossier, "bo-7537-ar.pdf")
            )
        )

    def test_telecharger_sans_article_extrait_zero_brouillon(self):
        with patch("urllib.request.urlopen") as ouvrir, patch(
            "corpus.management.commands.watch_bo"
            ".extraire_articles_bo_pdf",
            return_value=[],
        ):
            ouvrir.return_value = ReponseFausse(PDF_VALIDE)
            texte = self._appeler()
        self.assertIn("0 article extrait", texte)
        self.assertIn("0 brouillon(s)", texte)
        self.assertEqual(VeilleBO.objects.count(), 0)

    def test_detection_seule_sans_http(self):
        sortie = StringIO()
        with patch("urllib.request.urlopen") as ouvrir:
            ouvrir.side_effect = AssertionError(
                "aucun appel HTTP attendu"
            )
            call_command("watch_bo", stdout=sortie)
        self.assertIn("1 texte(s) a re-verifier", sortie.getvalue())
        self.assertEqual(ouvrir.call_count, 0)
