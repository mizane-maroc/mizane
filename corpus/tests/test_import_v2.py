"""Tests v2 de l'importeur du corpus Mizane : marqueur "art.",
table des 20 codes, accents, "du dahir" / "du decret", reset
sur code non mappe, hors plage, marquage abroge DOC, decisions
CPC, code apres numero d'article, exposition du statut par l'API.

Le fichier Markdown de test est un contenu CLAIREMENT FAUX, cree
pour le test seulement : domaine "TEST", question de test sans
contenu juridique. Il ne contient aucun droit invente et ne sert
qu'a verifier le mecanisme d'import.
"""

import json
import tempfile
from pathlib import Path

from django.test import TestCase

from corpus.management.commands.importer_corpus import (
    RE_ARTICLE,
    charger_attributions_hors_plage,
    charger_doc_abroges,
    executer_import,
    extraire_references_point2,
    numeros_apres_art,
)
from corpus.models import ArticleBO, QuestionVerifiee
from moteur.services import MoteurReponses


def lois_articles(articles):
    """Liste (loi_numero, article_numero) des articles extraits."""
    return [
        (a["loi_numero"], a["article_numero"]) for a in articles
    ]


def categories(ecarts):
    return [c for c, _d in ecarts]


def contenu_question(point2):
    return (
        "# Mizane : Phase 0 : Corpus TEST\n\n"
        "**Date de constitution :** 2026-11-18\n\n"
        "## 1. Bloc TEST\n\n"
        "### Q1. Question de test\n\n"
        "**1. Explication simple.** Point de test 1.\n\n"
        "**2. Extrait exact du texte officiel.** " + point2 + "\n\n"
        "**3. Ce que ca change pour toi.** Point de test 3.\n\n"
        "**4. Etapes.** Point de test 4.\n\n"
        "**5. Documents.** Point de test 5.\n\n"
        "**6. Ou et quand.** Point de test 6.\n\n"
        "**7. Avertissement.** Point de test 7.\n\n"
        "**8. Source cliquable.** Point de test 8.\n"
    )


class TestMarqueurArt(TestCase):
    def test_art_abrege_avec_point(self):
        articles, _ = extraire_references_point2(
            "art. 5 de la loi n° 65-99."
        )
        self.assertEqual(
            lois_articles(articles), [("65-99", "5")]
        )

    def test_art_abrege_sans_point(self):
        articles, _ = extraire_references_point2(
            "art 5 de la loi n° 65-99."
        )
        self.assertEqual(
            lois_articles(articles), [("65-99", "5")]
        )

    def test_segment_tempere_sarrete_avant_le_marqueur_suivant(self):
        trouve = RE_ARTICLE.search(
            "art. 5, art. 6 de la loi n° 70-03"
        )
        self.assertEqual(trouve.group(1), "5, ")
        self.assertNotIn("art. 6", trouve.group(1))

    def test_segment_tempere_deux_lois_distinctes(self):
        articles, _ = extraire_references_point2(
            "Code pénal, art. 5, art. 6 de la loi n° 65-99."
        )
        self.assertEqual(
            lois_articles(articles),
            [("1-59-413", "5"), ("65-99", "6")],
        )


class TestCodesNommes(TestCase):
    def test_formes_accentuees(self):
        cas = [
            ("Code pénal, article 5.", ("1-59-413", "5")),
            ("Code de procédure civile, article 5.", ("58-25", "5")),
            ("Code de procédure pénale, article 5.", ("22-1", "5")),
            ("Code de la nationalité, article 5.", ("1-58-250", "5")),
            ("Code du travail, article 5.", ("65-99", "5")),
            ("Code de la famille, article 5.", ("70-3", "5")),
            ("Code de la route, article 5.", ("52-5", "5")),
            ("Code des assurances, article 5.", ("17-99", "5")),
            ("Code des droits réels, article 5.", ("39-8", "5")),
            ("Code de la presse, article 5.", ("88-13", "5")),
        ]
        for texte, attendu in cas:
            with self.subTest(texte=texte):
                articles, _ = extraire_references_point2(texte)
                self.assertEqual(lois_articles(articles), [attendu])

    def test_forme_sans_accent_reconnue_aussi(self):
        articles, _ = extraire_references_point2(
            "Code penal, article 5."
        )
        self.assertEqual(
            lois_articles(articles), [("1-59-413", "5")]
        )

    def test_variantes_de_preposition(self):
        # "code du commerce" (1 occurrence dans le corpus) et
        # "code de la procédure civile" (avec "la").
        cas = [
            ("code du commerce, article 5.", ("15-95", "5")),
            (
                "code de la procédure civile, article 5.",
                ("58-25", "5"),
            ),
        ]
        for texte, attendu in cas:
            with self.subTest(texte=texte):
                articles, _ = extraire_references_point2(texte)
                self.assertEqual(lois_articles(articles), [attendu])

    def test_sigles_doc_cgi_et_moudawana(self):
        cas = [
            ("DOC, art. 230.", ("DOC", "230")),
            ("CGI, art. 12.", ("CGI", "12")),
            (
                "Code général des impôts, article 12.",
                ("CGI", "12"),
            ),
            ("Moudawana, article 79.", ("70-3", "79")),
            (
                "dahir des obligations et des contrats, article 230.",
                ("DOC", "230"),
            ),
            (
                "Code des obligations et contrats, article 77.",
                ("DOC", "77"),
            ),
        ]
        for texte, attendu in cas:
            with self.subTest(texte=texte):
                articles, _ = extraire_references_point2(texte)
                self.assertEqual(lois_articles(articles), [attendu])

    def test_sigle_doc_minuscule_non_reconnu(self):
        # "doc" minuscule apparait dans des URL et des noms de
        # fichiers, jamais comme sigle du DOC.
        articles, ecarts = extraire_references_point2(
            "voir le fichier texte-doc-1913.pdf, art. 230."
        )
        self.assertEqual(articles, [])
        self.assertIn("article sans loi identifiable", categories(ecarts))


class TestCodeApresArticle(TestCase):
    def test_articles_du_code_du_travail(self):
        articles, _ = extraire_references_point2(
            "articles 135 et 136 du Code du travail."
        )
        self.assertEqual(
            lois_articles(articles),
            [("65-99", "135"), ("65-99", "136")],
        )

    def test_articles_du_doc(self):
        articles, _ = extraire_references_point2(
            "art. 79 et 80 du DOC (voir Q16 et Q17)."
        )
        self.assertEqual(
            lois_articles(articles),
            [("DOC", "79"), ("DOC", "80")],
        )

    def test_article_du_code_penal(self):
        articles, _ = extraire_references_point2(
            "Les articles 601, 602, 603 et 609 du Code pénal "
            "ont été lus."
        )
        self.assertEqual(
            lois_articles(articles),
            [
                ("1-59-413", "601"),
                ("1-59-413", "602"),
                ("1-59-413", "603"),
                ("1-59-413", "609"),
            ],
        )

    def test_code_generique_apres_article_n_ecrase_pas_la_loi(self):
        articles, _ = extraire_references_point2(
            "Loi n° 65-99, art. 5 du Code de conduite interne."
        )
        self.assertEqual(
            lois_articles(articles), [("65-99", "5")]
        )


class TestLoiApresArticle(TestCase):
    def test_du_dahir(self):
        articles, _ = extraire_references_point2(
            "article 19 du dahir n° 1-59-413."
        )
        self.assertEqual(
            lois_articles(articles), [("1-59-413", "19")]
        )

    def test_du_dahir_loi(self):
        articles, _ = extraire_references_point2(
            "article 19 du dahir-loi n° 1-74-447."
        )
        self.assertEqual(
            lois_articles(articles), [("1-74-447", "19")]
        )

    def test_du_decret(self):
        articles, _ = extraire_references_point2(
            "article 19 du décret n° 2-22-431."
        )
        self.assertEqual(
            lois_articles(articles), [("2-22-431", "19")]
        )

    def test_de_la_loi_et_loi_organique(self):
        articles, _ = extraire_references_point2(
            "article 19 de la loi n° 70-03."
        )
        self.assertEqual(
            lois_articles(articles), [("70-3", "19")]
        )
        articles, _ = extraire_references_point2(
            "article 19 de la loi organique n° 1-14."
        )
        self.assertEqual(
            lois_articles(articles), [("1-14", "19")]
        )

    def test_de_la_constitution_sans_numero(self):
        articles, _ = extraire_references_point2(
            "article 140 de la Constitution."
        )
        self.assertEqual(
            lois_articles(articles), [("Constitution 2011", "140")]
        )


class TestResetCodeNonMappe(TestCase):
    def test_code_civil_reinitialise(self):
        articles, ecarts = extraire_references_point2(
            "Code du travail, article 5. Code civil, article 6."
        )
        self.assertEqual(
            lois_articles(articles), [("65-99", "5")]
        )
        self.assertIn(
            "code nomme sans numero de loi", categories(ecarts)
        )

    def test_reset_pour_les_articles_suivants(self):
        articles, ecarts = extraire_references_point2(
            "Code du travail, article 5. "
            "Code électoral, article 6. Article 7."
        )
        self.assertEqual(
            lois_articles(articles), [("65-99", "5")]
        )
        self.assertEqual(
            categories(ecarts).count("article sans loi identifiable"),
            2,
        )

    def test_codes_non_mappes(self):
        cas = [
            "Code de commerce maritime, article 5.",
            "Code électoral, article 5.",
            "Code de déontologie médicale, article 5.",
            "Code de déontologie des médecins, article 5.",
            "Code des investissements agricoles, article 5.",
            "Code des devoirs professionnels, article 5.",
            "Code de procédure pénale algérien, article 5.",
            "Code des valeurs mobilières, article 5.",
        ]
        for texte in cas:
            with self.subTest(texte=texte):
                articles, ecarts = extraire_references_point2(texte)
                self.assertEqual(articles, [])
                self.assertIn(
                    "code nomme sans numero de loi",
                    categories(ecarts),
                )


class TestHorsPlage(TestCase):
    def test_travail_au_dela_du_maximum(self):
        articles, ecarts = extraire_references_point2(
            "Code du travail, article 600."
        )
        self.assertEqual(articles, [])
        self.assertIn(
            "article hors plage, non lie", categories(ecarts)
        )
        self.assertIn("loi 65-99, art. 600", [d for _c, d in ecarts])

    def test_travail_au_maximum_lie(self):
        articles, _ = extraire_references_point2(
            "Code du travail, article 589."
        )
        self.assertEqual(
            lois_articles(articles), [("65-99", "589")]
        )

    def test_article_zero_non_lie(self):
        articles, ecarts = extraire_references_point2(
            "Code pénal, art. 0."
        )
        self.assertEqual(articles, [])
        self.assertIn(
            "article hors plage, non lie", categories(ecarts)
        )

    def test_route_319_non_lie(self):
        articles, _ = extraire_references_point2(
            "Code de la route, article 319."
        )
        self.assertEqual(articles, [])

    def test_numero_avec_suffixe_utilise_la_base(self):
        # 429-1 : base 429, dans la plage du DOC (max 1250).
        articles, _ = extraire_references_point2(
            "DOC, article 429-1."
        )
        self.assertEqual(
            lois_articles(articles), [("DOC", "429-1")]
        )

    def test_loi_sans_maximum_connu_non_controlee(self):
        articles, _ = extraire_references_point2(
            "article 23 de la loi n° 41-90."
        )
        self.assertEqual(
            lois_articles(articles), [("41-90", "23")]
        )


class TestDecisionsCPC(TestCase):
    def test_decision_41_90_lie_vers_le_dahir_1_74_447(self):
        articles, _ = extraire_references_point2(
            "Code de procédure civile, article 23.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "41-90"},
        )
        self.assertEqual(
            lois_articles(articles), [("1-74-447", "23")]
        )
        self.assertEqual(
            articles[0]["loi_nom"],
            "Ancien Code de procédure civile (dahir 1-74-447)",
        )

    def test_decision_58_25(self):
        articles, _ = extraire_references_point2(
            "Code de procédure civile, article 23.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "58-25"},
        )
        self.assertEqual(
            lois_articles(articles), [("58-25", "23")]
        )

    def test_decision_ambigu_ne_lie_pas(self):
        articles, ecarts = extraire_references_point2(
            "Code de procédure civile, article 23.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "ambigu"},
        )
        self.assertEqual(articles, [])
        self.assertIn(
            "CPC ambigu, en attente avocat", categories(ecarts)
        )

    def test_sans_decision_defaut_58_25(self):
        articles, _ = extraire_references_point2(
            "Code de procédure civile, article 23.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={},
        )
        self.assertEqual(
            lois_articles(articles), [("58-25", "23")]
        )

    def test_decision_41_90_via_du_code(self):
        articles, _ = extraire_references_point2(
            "article 23 du Code de procédure civile.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "41-90"},
        )
        self.assertEqual(
            lois_articles(articles), [("1-74-447", "23")]
        )

    def test_decision_ambigu_via_du_code(self):
        articles, ecarts = extraire_references_point2(
            "article 23 du Code de procédure civile.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "ambigu"},
        )
        self.assertEqual(articles, [])
        self.assertIn(
            "CPC ambigu, en attente avocat", categories(ecarts)
        )

    def test_citation_explicite_41_90_reste_telle_quelle(self):
        # Seule la decision CPC redirige vers 1-74-447. Une
        # citation explicite "de la loi 41-90" est liee telle
        # qu'elle est ecrite ; c'est a l'avocat de trancher si
        # ces citations visent en fait l'ancien CPC.
        articles, _ = extraire_references_point2(
            "article 23 de la loi n° 41-90."
        )
        self.assertEqual(
            lois_articles(articles), [("41-90", "23")]
        )


class BaseImportFichier(TestCase):
    def setUp(self):
        self.repertoire = tempfile.TemporaryDirectory()
        self.racine = Path(self.repertoire.name)

    def tearDown(self):
        self.repertoire.cleanup()

    def _ecrire_json(self, nom, donnees):
        chemin = self.racine / nom
        chemin.write_text(
            json.dumps(donnees, ensure_ascii=False), encoding="utf-8"
        )
        return chemin

    def _importer(
        self, point2, doc_abroges=None, cpc_decisions=None,
        attributions=None, dry_run=False,
    ):
        chemin_fichier = self.racine / "phase0-test-corpus.md"
        chemin_fichier.write_text(
            contenu_question(point2), encoding="utf-8"
        )
        return executer_import(
            [chemin_fichier],
            dry_run=dry_run,
            chemin_doc_abroges=doc_abroges,
            chemin_cpc_decisions=cpc_decisions,
            chemin_attributions=attributions,
        )


class TestImportAbroges(BaseImportFichier):
    def test_creation_avec_statut_abroge(self):
        fichier_abroges = self._ecrire_json(
            "doc_abroges.json", {"abroges": ["230"]}
        )
        self._importer("DOC, art. 230.", doc_abroges=fichier_abroges)
        article = ArticleBO.objects.get(
            loi_numero="DOC", article_numero="230"
        )
        self.assertEqual(article.statut, "abroge")

    def test_article_doc_non_abroge_reste_en_vigueur(self):
        fichier_abroges = self._ecrire_json(
            "doc_abroges.json", {"abroges": ["230"]}
        )
        self._importer("DOC, art. 231.", doc_abroges=fichier_abroges)
        article = ArticleBO.objects.get(
            loi_numero="DOC", article_numero="231"
        )
        self.assertEqual(article.statut, "en_vigueur")

    def test_mise_a_jour_d_une_ligne_existante(self):
        fichier_vide = self._ecrire_json(
            "doc_abroges.json", {"abroges": []}
        )
        self._importer("DOC, art. 230.", doc_abroges=fichier_vide)
        self.assertEqual(
            ArticleBO.objects.get(
                loi_numero="DOC", article_numero="230"
            ).statut,
            "en_vigueur",
        )
        fichier_plein = self._ecrire_json(
            "doc_abroges2.json", {"abroges": ["230"]}
        )
        self._importer("DOC, art. 230.", doc_abroges=fichier_plein)
        self.assertEqual(
            ArticleBO.objects.get(
                loi_numero="DOC", article_numero="230"
            ).statut,
            "abroge",
        )

    def test_fichier_absent_aucun_abroge(self):
        self._importer(
            "DOC, art. 230.",
            doc_abroges=self.racine / "absent.json",
        )
        article = ArticleBO.objects.get(
            loi_numero="DOC", article_numero="230"
        )
        self.assertEqual(article.statut, "en_vigueur")

    def test_fichier_reel_abroges_vide_ne_marque_rien(self):
        # Fichier reel : 93 references examinees, cle "abroges"
        # vide (aucun article abroge constate). Le chargeur
        # ignore la cle "references" et ne marque rien.
        fichier = self._ecrire_json(
            "doc_abroges.json",
            {"abroges": [], "references": [
                {"domaine": "test", "numero": 1, "article": "573"}
            ]},
        )
        self.assertEqual(charger_doc_abroges(fichier), set())
        self._importer("DOC, art. 573.", doc_abroges=fichier)
        article = ArticleBO.objects.get(
            loi_numero="DOC", article_numero="573"
        )
        self.assertEqual(article.statut, "en_vigueur")


class TestImportCPC(BaseImportFichier):
    def _decisions(self, decision):
        return self._ecrire_json(
            "cpc_decisions.json",
            {"decisions": [
                {
                    "domaine": "test",
                    "numero": 1,
                    "decision": decision,
                    "motif": "test",
                }
            ]},
        )

    def test_import_decision_41_90_vers_1_74_447(self):
        self._importer(
            "Code de procédure civile, article 23.",
            cpc_decisions=self._decisions("41-90"),
        )
        self.assertTrue(
            ArticleBO.objects.filter(
                loi_numero="1-74-447", article_numero="23"
            ).exists()
        )
        self.assertFalse(
            ArticleBO.objects.filter(loi_numero="41-90").exists()
        )

    def test_import_decision_ambigu_ne_lie_rien(self):
        self._importer(
            "Code de procédure civile, article 23.",
            cpc_decisions=self._decisions("ambigu"),
        )
        self.assertEqual(ArticleBO.objects.count(), 0)
        question = QuestionVerifiee.objects.get(numero=1)
        self.assertEqual(question.articles.count(), 0)

    def test_import_sans_fichier_defaut_58_25(self):
        self._importer(
            "Code de procédure civile, article 23.",
            cpc_decisions=self.racine / "absent.json",
        )
        self.assertTrue(
            ArticleBO.objects.filter(
                loi_numero="58-25", article_numero="23"
            ).exists()
        )


class TestApiStatut(BaseImportFichier):
    def test_rendre_expose_le_statut_abroge(self):
        fichier_abroges = self._ecrire_json(
            "doc_abroges.json", {"abroges": ["230"]}
        )
        self._importer("DOC, art. 230.", doc_abroges=fichier_abroges)
        question = QuestionVerifiee.objects.get(numero=1)
        rendu = MoteurReponses().rendre(question, "fr")
        self.assertEqual(len(rendu["sources"]), 1)
        self.assertEqual(rendu["sources"][0]["statut"], "abroge")
        self.assertEqual(rendu["sources"][0]["loi_numero"], "DOC")


class TestDryRun(BaseImportFichier):
    def test_dry_run_necrit_rien_mais_compte(self):
        stats = self._importer(
            "Code du travail, article 5. Code pénal, article 6.",
            dry_run=True,
        )
        self.assertEqual(stats["articles_distincts_trouves"], 2)
        self.assertEqual(QuestionVerifiee.objects.count(), 0)
        self.assertEqual(ArticleBO.objects.count(), 0)


class TestSiglesCPCPPCP(TestCase):
    def test_sigle_cpc_avant_article_decision_ancien(self):
        articles, _ = extraire_references_point2(
            "CPC, art. 149.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "41-90"},
        )
        self.assertEqual(
            lois_articles(articles), [("1-74-447", "149")]
        )

    def test_sigle_cpc_apres_article_decision_ancien(self):
        articles, _ = extraire_references_point2(
            "(art. 149 CPC).",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "41-90"},
        )
        self.assertEqual(
            lois_articles(articles), [("1-74-447", "149")]
        )

    def test_sigle_cpc_apres_article_sans_preposition(self):
        articles, _ = extraire_references_point2(
            "art. 89 CPC.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "41-90"},
        )
        self.assertEqual(
            lois_articles(articles), [("1-74-447", "89")]
        )

    def test_sigle_cpp(self):
        articles, _ = extraire_references_point2("CPP, art. 5.")
        self.assertEqual(lois_articles(articles), [("22-1", "5")])

    def test_sigle_cp(self):
        articles, _ = extraire_references_point2("CP, art. 480.")
        self.assertEqual(
            lois_articles(articles), [("1-59-413", "480")]
        )

    def test_sigle_cpc_decision_58_25(self):
        articles, _ = extraire_references_point2(
            "CPC, art. 5.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "58-25"},
        )
        self.assertEqual(lois_articles(articles), [("58-25", "5")])

    def test_sigle_cpc_decision_ambigu_ne_lie_pas(self):
        articles, ecarts = extraire_references_point2(
            "CPC, art. 5.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "ambigu"},
        )
        self.assertEqual(articles, [])
        self.assertIn(
            "CPC ambigu, en attente avocat", categories(ecarts)
        )

    def test_sigle_cpc_apres_article_decision_ambigu(self):
        articles, ecarts = extraire_references_point2(
            "art. 149 CPC.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "ambigu"},
        )
        self.assertEqual(articles, [])
        self.assertIn(
            "CPC ambigu, en attente avocat", categories(ecarts)
        )

    def test_sigle_cpp_apres_article_sans_preposition(self):
        articles, _ = extraire_references_point2("art. 5 CPP.")
        self.assertEqual(lois_articles(articles), [("22-1", "5")])


class TestEtSuivants(TestCase):
    def test_et_suivants_du_code_ancien(self):
        articles, _ = extraire_references_point2(
            "art. 37 et suivants du Code de procédure civile.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "41-90"},
        )
        self.assertEqual(
            lois_articles(articles), [("1-74-447", "37")]
        )

    def test_et_suivants_du_code_nouveau(self):
        articles, _ = extraire_references_point2(
            "art. 37 et suivants du Code de procédure civile.",
            domaine_slug="test",
            numero_question=1,
            cpc_decisions={("test", 1): "58-25"},
        )
        self.assertEqual(lois_articles(articles), [("58-25", "37")])

    def test_et_suivants_du_code_du_travail(self):
        articles, _ = extraire_references_point2(
            "art. 37 et suivants du Code du travail."
        )
        self.assertEqual(
            lois_articles(articles), [("65-99", "37")]
        )

    def test_et_suivant_singulier(self):
        articles, _ = extraire_references_point2(
            "art. 37 et suivant du Code du travail."
        )
        self.assertEqual(
            lois_articles(articles), [("65-99", "37")]
        )


class TestConstitutionNue(TestCase):
    def test_constitution_nue_suivie_d_un_article(self):
        articles, _ = extraire_references_point2(
            "Constitution, art. 120."
        )
        self.assertEqual(
            lois_articles(articles), [("Constitution 2011", "120")]
        )

    def test_constitution_avec_annee_sans_de(self):
        articles, _ = extraire_references_point2(
            "Constitution 2011, art. 29."
        )
        self.assertEqual(
            lois_articles(articles), [("Constitution 2011", "29")]
        )

    def test_constitution_annee_complete_toujours(self):
        articles, _ = extraire_references_point2(
            "Constitution de 2011, art. 29."
        )
        self.assertEqual(
            lois_articles(articles), [("Constitution 2011", "29")]
        )

    def test_constitution_nue_persiste_sur_la_ligne(self):
        articles, _ = extraire_references_point2(
            "Constitution, art. 118. Art. 119. Art. 120."
        )
        self.assertEqual(
            lois_articles(articles),
            [
                ("Constitution 2011", "118"),
                ("Constitution 2011", "119"),
                ("Constitution 2011", "120"),
            ],
        )

    def test_constitution_minuscule_non_reconnue(self):
        # "constitution de partie civile" n'est pas la loi
        # fondamentale : aucun lien vers la Constitution.
        articles, ecarts = extraire_references_point2(
            "constitution de partie civile, art. 5."
        )
        self.assertNotIn(
            ("Constitution 2011", "5"), lois_articles(articles)
        )
        self.assertIn(
            "article sans loi identifiable", categories(ecarts)
        )


class TestOrphelins(BaseImportFichier):
    def test_orphelins_supprimes_en_fin_d_import(self):
        ArticleBO.objects.create(
            loi_numero="65-99", article_numero="999"
        )
        stats = self._importer("Code du travail, article 5.")
        self.assertEqual(stats["articles_orphelins_supprimes"], 1)
        self.assertFalse(
            ArticleBO.objects.filter(article_numero="999").exists()
        )
        self.assertTrue(
            ArticleBO.objects.filter(
                loi_numero="65-99", article_numero="5"
            ).exists()
        )

    def test_dry_run_ne_supprime_pas_les_orphelins(self):
        ArticleBO.objects.create(
            loi_numero="65-99", article_numero="999"
        )
        stats = self._importer(
            "Code du travail, article 5.", dry_run=True
        )
        self.assertEqual(stats["articles_orphelins_supprimes"], 0)
        self.assertTrue(
            ArticleBO.objects.filter(article_numero="999").exists()
        )


class TestNumerosApresArt(TestCase):
    def test_annee_apres_un_article_n_est_pas_liee(self):
        # "art. 141, 1959" : 1959 est l'annee de l'ancien code,
        # pas un article (police Q15 et Q32).
        numeros, trop_large, _fin = numeros_apres_art("141, 1959")
        self.assertEqual(numeros, ["141"])
        self.assertFalse(trop_large)

    def test_annees_recentes_apres_un_article(self):
        for segment, attendu in [
            ("6, 2015", ["6"]),
            ("22, 2023", ["22"]),
            ("186, 2026", ["186"]),
        ]:
            with self.subTest(segment=segment):
                numeros, _, _ = numeros_apres_art(segment)
                self.assertEqual(numeros, attendu)

    def test_numero_a_quatre_chiffres_sous_1500_garde(self):
        # Un numero a quatre chiffres sous 1500 reste un article
        # possible (DOC, max 1250) : "art. 1092, 1093".
        for segment, attendu in [
            ("1092, 1093", ["1092", "1093"]),
            ("996, 1056", ["996", "1056"]),
            ("62, 1099", ["62", "1099"]),
        ]:
            with self.subTest(segment=segment):
                numeros, _, _ = numeros_apres_art(segment)
                self.assertEqual(numeros, attendu)

    def test_montant_avec_espace_des_milliers_non_lie(self):
        # "art. 370, 200 a 1 000 dirhams" : 1 000 est un montant,
        # pas un article ; le 200 de la fourchette ne doit pas
        # rester lie non plus, et aucun art. 0 ne doit sortir.
        numeros, trop_large, _ = numeros_apres_art(
            "370, 200 à 1 000 dirhams "
        )
        self.assertEqual(numeros, ["370"])
        self.assertFalse(trop_large)
        numeros, _, _ = numeros_apres_art(
            "372, 200 à 2 000 dirhams "
        )
        self.assertEqual(numeros, ["372"])

    def test_plage_de_montants_non_liee(self):
        # "art. 503-1, 5 000 a 50 000 DH" (travail-domestique
        # Q99) : seule la reference 503-1 est un article.
        numeros, trop_large, _ = numeros_apres_art(
            "503-1, 5 000 à 50 000 DH, est confirmé"
        )
        self.assertEqual(numeros, ["503-1"])
        self.assertFalse(trop_large)

    def test_montant_seul_non_lie(self):
        for segment in ["5 000", "1 000", "2 000 000", "100 000"]:
            with self.subTest(segment=segment):
                numeros, _, _ = numeros_apres_art(segment)
                self.assertEqual(numeros, [])

    def test_plage_de_montants_seule_non_liee(self):
        numeros, _, _ = numeros_apres_art("200 à 2 000")
        self.assertEqual(numeros, [])

    def test_nombre_sans_espace_garde(self):
        # Un nombre ecrit sans espace reste un numero, meme a
        # quatre chiffres : c'est le controle hors plage qui
        # decide ensuite, pas le parseur de numeros.
        numeros, _, _ = numeros_apres_art("1000")
        self.assertEqual(numeros, ["1000"])

    def test_plages_d_articles_normales_intactes(self):
        numeros, _, _ = numeros_apres_art("1 à 4")
        self.assertEqual(numeros, ["1", "2", "3", "4"])
        numeros, _, _ = numeros_apres_art("607-3 à 607-11")
        self.assertEqual(
            numeros,
            ["607-3", "607-4", "607-5", "607-6", "607-7",
             "607-8", "607-9", "607-10", "607-11"],
        )


class TestAttributionsHorsPlage(TestCase):
    def test_chargement_fichier_absent(self):
        self.assertEqual(
            charger_attributions_hors_plage(
                Path("/tmp/nonexistent-attributions-xyz.json")
            ),
            {},
        )

    def test_chargement_ignore_les_entrees_incompletes(self):
        with tempfile.TemporaryDirectory() as repertoire:
            chemin = Path(repertoire) / "attributions.json"
            chemin.write_text(
                json.dumps(
                    {"attributions": [
                        {
                            "domaine": "famille",
                            "numero": 21,
                            "article": "481",
                            "loi_numero": "70-03",
                            "loi_nom": "Code de la famille",
                            "motif": "test",
                        },
                        {"domaine": "famille", "numero": 21},
                        {
                            "domaine": "famille",
                            "numero": "pas-un-nombre",
                            "article": "482",
                            "loi_numero": "1-59-413",
                            "loi_nom": "Code pénal",
                        },
                    ]},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            charge = charger_attributions_hors_plage(chemin)
        self.assertEqual(
            charge,
            {("famille", 21, "481"): ("70-3", "Code de la famille")},
        )

    def test_fichier_reel_contient_les_cinq_reattributions(self):
        charge = charger_attributions_hors_plage()
        self.assertEqual(
            charge,
            {
                ("famille", 21, "481"): (
                    "1-59-413", "Code pénal",
                ),
                ("penal", 10, "534"): (
                    "1-59-413", "Code pénal",
                ),
                ("procedure-civile", 27, "204"): (
                    "58-25",
                    "Code de procédure civile (loi 58-25)",
                ),
                ("procedure-civile", 27, "217"): (
                    "58-25",
                    "Code de procédure civile (loi 58-25)",
                ),
                ("procedure-civile", 27, "221"): (
                    "58-25",
                    "Code de procédure civile (loi 58-25)",
                ),
            },
        )

    def test_famille_q21_reattribue_au_code_penal(self):
        point2 = (
            "Compléments, Code pénal arts. 479 à 483.\n"
            "Art. 479. Texte.\n"
            "Art. 480. Texte.\n"
            "Art. 480-1 (ajouté par la loi 103-13). Texte selon "
            "l'art. 53 de la Moudawana.\n"
            "Art. 481 (modifié par la loi 103-13). Texte.\n"
            "Art. 482. Texte."
        )
        attributions = {
            ("famille", 21, "481"): ("1-59-413", "Code pénal"),
        }
        articles, ecarts = extraire_references_point2(
            point2,
            domaine_slug="famille",
            numero_question=21,
            attributions=attributions,
        )
        trouves = lois_articles(articles)
        self.assertIn(("1-59-413", "479"), trouves)
        self.assertIn(("1-59-413", "480"), trouves)
        self.assertIn(("1-59-413", "480-1"), trouves)
        self.assertIn(("1-59-413", "481"), trouves)
        self.assertNotIn(
            "article hors plage, non lie", categories(ecarts)
        )

    def test_sans_attribution_le_comportement_ne_change_pas(self):
        # Sans le fichier de re-attribution, le meme texte
        # signale toujours l'art. 481 Moudawana hors plage :
        # c'est la re-attribution qui corrige, pas le parseur.
        point2 = (
            "Compléments, Code pénal arts. 479 à 483.\n"
            "Art. 480-1 (ajouté par la loi 103-13). Texte selon "
            "l'art. 53 de la Moudawana.\n"
            "Art. 481 (modifié par la loi 103-13). Texte."
        )
        _articles, ecarts = extraire_references_point2(
            point2,
            domaine_slug="famille",
            numero_question=21,
        )
        self.assertIn(
            "article hors plage, non lie", categories(ecarts)
        )
        self.assertIn(
            "loi 70-3, art. 481", [d for _c, d in ecarts]
        )

    def test_penal_q10_reattribue_au_code_penal(self):
        point2 = (
            "Code pénal, articles 534 à 536.\n"
            "Art. 534. Texte.\n"
            "Art. 535. Texte.\n"
            "Art. 536. Texte.\n"
            "Complément : l'art. 526-1, ajouté par la loi "
            "n° 103-13, punit séparément l'un des conjoints qui "
            "dissipe ses biens pour contourner les dispositions "
            "du Code de la famille ; ce n'est pas le vol de "
            "l'art. 534."
        )
        attributions = {
            ("penal", 10, "534"): ("1-59-413", "Code pénal"),
        }
        articles, ecarts = extraire_references_point2(
            point2,
            domaine_slug="penal",
            numero_question=10,
            attributions=attributions,
        )
        trouves = lois_articles(articles)
        self.assertIn(("1-59-413", "534"), trouves)
        self.assertIn(("1-59-413", "535"), trouves)
        self.assertIn(("1-59-413", "536"), trouves)
        self.assertNotIn(
            "article hors plage, non lie", categories(ecarts)
        )

    def test_procedure_civile_q27_reattribue_au_cpc(self):
        point2 = (
            "Art. 200. Texte.\n"
            "Art. 202. Texte.\n"
            "Art. 203. Texte.\n"
            "Art. 204. Arabe : texte avec مدونة الأوقاف.\n"
            "Traduction : il peut être formé appel sous réserve "
            "de l'article 93 du Code des habous.\n"
            "Art. 217. Texte.\n"
            "Art. 221. Texte."
        )
        attributions = {
            ("procedure-civile", 27, "204"): (
                "58-25",
                "Code de procédure civile (loi 58-25)",
            ),
            ("procedure-civile", 27, "217"): (
                "58-25",
                "Code de procédure civile (loi 58-25)",
            ),
            ("procedure-civile", 27, "221"): (
                "58-25",
                "Code de procédure civile (loi 58-25)",
            ),
        }
        articles, ecarts = extraire_references_point2(
            point2,
            domaine_slug="procedure-civile",
            numero_question=27,
            attributions=attributions,
        )
        trouves = lois_articles(articles)
        self.assertIn(("58-25", "204"), trouves)
        self.assertIn(("58-25", "217"), trouves)
        self.assertIn(("58-25", "221"), trouves)
        # Le vrai renvoi au habous (art. 93) est preserve.
        self.assertIn(("1-9-236", "93"), trouves)
        self.assertNotIn(
            "article hors plage, non lie", categories(ecarts)
        )

    def test_police_1959_non_lie_garde_141_147_148(self):
        point2 = (
            "Art. 142 CPP : texte.\n"
            "Art. 143 CPP : texte.\n"
            "Art. 153 CPP : texte.\n"
            "Art. 147 CPP : texte. Art. 148 : texte. "
            "(Correction : la limite de 24 heures est confirmée "
            "dans le code de 2002, art. 147-148, et non "
            "seulement dans l'ancien code, art. 141, 1959.)\n"
            "Art. 80 CPP : texte."
        )
        articles, ecarts = extraire_references_point2(point2)
        trouves = lois_articles(articles)
        self.assertIn(("22-1", "141"), trouves)
        self.assertIn(("22-1", "147"), trouves)
        self.assertIn(("22-1", "148"), trouves)
        self.assertNotIn(("22-1", "1959"), trouves)
        self.assertNotIn(
            "article hors plage, non lie", categories(ecarts)
        )

    def test_tribunal_montants_non_lies(self):
        point2 = (
            "Code pénal, art. 368 à 376 : faux témoignage.\n"
            "Art. 370, 200 à 1 000 dirhams ; art. 371, "
            "60 à 200 dirhams ; art. 372, 200 à 2 000 dirhams."
        )
        articles, ecarts = extraire_references_point2(point2)
        trouves = lois_articles(articles)
        self.assertIn(("1-59-413", "370"), trouves)
        self.assertIn(("1-59-413", "372"), trouves)
        self.assertNotIn(
            "0", [numero for _loi, numero in trouves]
        )
        self.assertNotIn(
            "article hors plage, non lie", categories(ecarts)
        )

    def test_attribution_ne_redirige_pas_une_attribution_correcte(self):
        # La re-attribution ne s'applique que si la loi courante
        # est absente ou hors plage : un art. 5 du Code penal
        # reste au Code penal meme si une re-attribution existe
        # pour une autre question.
        articles, _ = extraire_references_point2(
            "Code pénal, article 5.",
            domaine_slug="test",
            numero_question=1,
            attributions={
                ("test", 1, "5"): ("65-99", "Code du travail"),
            },
        )
        self.assertEqual(
            lois_articles(articles), [("1-59-413", "5")]
        )


class TestImportAttributions(BaseImportFichier):
    def _fichier_attributions(self):
        return self._ecrire_json(
            "attributions.json",
            {"attributions": [
                {
                    "domaine": "test",
                    "numero": 1,
                    "article": "481",
                    "loi_numero": "1-59-413",
                    "loi_nom": "Code pénal",
                    "motif": "test",
                }
            ]},
        )

    def test_import_reattribue_au_code_penal(self):
        point2 = (
            "Compléments, Code pénal arts. 479 à 483.\n"
            "Art. 480-1 (ajouté par la loi 103-13). Texte selon "
            "l'art. 53 de la Moudawana.\n"
            "Art. 481 (modifié par la loi 103-13). Texte."
        )
        self._importer(
            point2, attributions=self._fichier_attributions()
        )
        self.assertTrue(
            ArticleBO.objects.filter(
                loi_numero="1-59-413", article_numero="481"
            ).exists()
        )
        self.assertFalse(
            ArticleBO.objects.filter(
                loi_numero="70-3", article_numero="481"
            ).exists()
        )
        question = QuestionVerifiee.objects.get(numero=1)
        self.assertTrue(
            question.articles.filter(
                loi_numero="1-59-413", article_numero="481"
            ).exists()
        )

    def test_import_sans_fichier_garde_l_ecart(self):
        point2 = (
            "Compléments, Code pénal arts. 479 à 483.\n"
            "Art. 480-1 (ajouté par la loi 103-13). Texte selon "
            "l'art. 53 de la Moudawana.\n"
            "Art. 481 (modifié par la loi 103-13). Texte."
        )
        self._importer(
            point2, attributions=self.racine / "absent.json"
        )
        self.assertFalse(
            ArticleBO.objects.filter(
                loi_numero="1-59-413", article_numero="481"
            ).exists()
        )
        self.assertFalse(
            ArticleBO.objects.filter(
                loi_numero="70-3", article_numero="481"
            ).exists()
        )
