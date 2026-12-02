"""Tests du rendu arabe et darija des PDF (point P2.11).

Reshaping + bidi, suppression des tirets interdits, repli
Helvetica si la police est absente, enregistrement de Noto
Sans Arabic si elle est presente, et generation d'un PDF avec
contenu arabe dans le Pacte et dans le recu.
"""
import io

import arabic_reshaper
from bidi.algorithm import get_display
from django.test import TestCase
from django.utils import timezone
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import Paragraph, SimpleDocTemplate

from communs.pdf_arabe import (
    NOM_POLICE_ARABE,
    NOM_POLICE_REPLI,
    contient_arabe,
    decouper_paragraphe_arabe,
    enregistrer_police_arabe_reportlab,
    formater_paragraphe_arabe_pdf,
    formater_texte_arabe_pdf,
)
from corpus.models import ArticleBO
from dossiers.services_pacte import generer_fiche_pacte
from dossiers.tests.test_pacte import (
    creer_question_test,
    texte_pdf,
)
from paiements.models import Paiement
from paiements.services import confirmer_paiement, initier_paiement
from paiements.services_recu import generer_pdf_recu
from paiements.tests.test_services_lot5 import creer_utilisateur


def _contient_arabe_extrait(texte):
    """Vrai si le texte extrait d'un PDF contient des lettres
    arabes, y compris sous forme de presentation (lettres
    liees) produites par le reshaper."""
    for caractere in texte:
        code = ord(caractere)
        if 0x0600 <= code <= 0x06FF:
            return True
        if 0xFB50 <= code <= 0xFEFF:
            return True
    return False


class TestFormaterTexteArabe(TestCase):
    def test_reshaping_et_bidi(self):
        original = "السلام عليكم"
        formate = formater_texte_arabe_pdf(original)
        # Lettres liees : le texte formate differe de l'original
        # et contient des formes de presentation arabes.
        self.assertNotEqual(formate, original)
        self.assertTrue(
            any(0xFE70 <= ord(c) <= 0xFEFF for c in formate)
        )
        self.assertTrue(contient_arabe(formate))

    def test_suppression_des_tirets(self):
        self.assertEqual(
            formater_texte_arabe_pdf("a\u2014b\u2013c"), "a-b-c"
        )
        formate = formater_texte_arabe_pdf(
            "السلام\u2014عليكم\u2013ورحمة"
        )
        self.assertNotIn("\u2014", formate)
        self.assertNotIn("\u2013", formate)
        self.assertIn("-", formate)

    def test_texte_sans_arabe_inchange(self):
        texte = "Bonjour, tout va bien. Prix : 149 DH."
        self.assertEqual(formater_texte_arabe_pdf(texte), texte)
        self.assertEqual(formater_texte_arabe_pdf(""), "")
        self.assertEqual(formater_texte_arabe_pdf(None), "")

    def test_detection_arabe(self):
        self.assertTrue(contient_arabe("salam السلام"))
        self.assertTrue(contient_arabe("بغيت غير بلاصتي"))
        self.assertFalse(contient_arabe("Bonjour tout le monde"))
        self.assertFalse(contient_arabe(""))
        self.assertFalse(contient_arabe(None))


class TestEnregistrerPoliceArabe(TestCase):
    def test_repli_helvetica_si_police_absente(self):
        nom = enregistrer_police_arabe_reportlab(
            "/tmp/chemin/qui/n/existe/pas.ttf"
        )
        self.assertEqual(nom, NOM_POLICE_REPLI)
        self.assertEqual(nom, "Helvetica")

    def test_enregistrement_police_si_presente(self):
        nom = enregistrer_police_arabe_reportlab()
        self.assertEqual(nom, NOM_POLICE_ARABE)
        self.assertIn(
            NOM_POLICE_ARABE,
            pdfmetrics.getRegisteredFontNames(),
        )
        police = pdfmetrics.getFont(NOM_POLICE_ARABE)
        self.assertIsNotNone(police)


class TestPdfArabePacte(TestCase):
    def _question_avec_article(self):
        question = creer_question_test()
        article = ArticleBO.objects.create(
            loi_numero="65-99",
            article_numero="532",
        )
        question.articles.add(article)
        return question

    def test_pacte_avec_nom_arabe(self):
        question = self._question_avec_article()
        pdf, _infos = generer_fiche_pacte(
            question,
            nom_citoyen="محمد بن أحمد",
            destinataire="صاحب الدار",
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        texte = texte_pdf(pdf)
        self.assertTrue(_contient_arabe_extrait(texte))
        self.assertNotIn("\u2014", texte)
        self.assertNotIn("\u2013", texte)
        # Le texte francais du cadre est toujours la.
        self.assertIn("Fiche de Rappel", texte)

    def test_pacte_tiret_dans_nom_arabe_supprime(self):
        question = self._question_avec_article()
        pdf, _infos = generer_fiche_pacte(
            question,
            nom_citoyen="محمد\u2014بن أحمد",
            destinataire="صاحب الدار",
        )
        texte = texte_pdf(pdf)
        self.assertNotIn("\u2014", texte)
        self.assertNotIn("\u2013", texte)


class TestPdfArabeRecu(TestCase):
    def _paiement_confirme(self):
        utilisateur = creer_utilisateur(
            "citoyen@example.com", "citoyen"
        )
        resultat = initier_paiement(
            utilisateur, "citoyen_mensuel", "CMI"
        )
        paiement = Paiement.objects.get(
            id=resultat["paiement_id"]
        )
        confirmer_paiement(paiement, "CMI-REF-ARABE-1")
        paiement.refresh_from_db()
        return paiement

    def test_recu_avec_reference_arabe(self):
        paiement = self._paiement_confirme()
        paiement.reference_transaction = "مرجع الدفع 123"
        paiement.save(update_fields=["reference_transaction"])
        pdf = generer_pdf_recu(
            paiement, "R-20261118-00000001", timezone.now()
        )
        self.assertTrue(pdf.startswith(b"%PDF"))
        lecteur = PdfReader(io.BytesIO(pdf))
        texte = "\n".join(
            (page.extract_text() or "")
            for page in lecteur.pages
        )
        self.assertTrue(_contient_arabe_extrait(texte))
        self.assertNotIn("\u2014", texte)
        self.assertNotIn("\u2013", texte)
        self.assertIn("Recu de paiement Mizane", texte)
        self.assertIn("149", texte)


class TestParagrapheArabeOrdreLignes(TestCase):
    """Regression : un paragraphe arabe doit se lire de haut en
    bas, dans l'ordre logique. Couper apres bidi inversait
    l'ordre des lignes : sur la page de controle P2.11, la
    phrase commenait sur la ligne du bas (elle se terminait
    par "مع", suite en haut)."""

    PARAGRAPHE = (
        "هذا الدليل يشرح لك حقوقك بلغة بسيطة. إذا واجهت مشكلة مع "
        "صاحب البيت أو مع المشغل، يمكنك أن تطالب بحقك بطريقة ودية "
        "قبل اللجوء إلى المحكمة."
    )

    def test_lignes_dans_l_ordre_logique(self):
        nom = enregistrer_police_arabe_reportlab()
        lignes = decouper_paragraphe_arabe(
            self.PARAGRAPHE, 250, nom, 11
        )
        self.assertGreater(len(lignes), 1)
        # Le debut logique est sur la premiere ligne, la fin
        # logique sur la derniere. Les lignes sont en ordre
        # d'affichage (bidi) : on cherche donc la forme
        # d'affichage du mot, pas sa forme logique.
        self.assertIn(
            get_display(arabic_reshaper.reshape("هذا")), lignes[0]
        )
        self.assertIn(
            get_display(arabic_reshaper.reshape("المحكمة")),
            lignes[-1],
        )
        for ligne in lignes:
            self.assertNotIn("\u2014", ligne)
            self.assertNotIn("\u2013", ligne)

    def test_paragraphe_sans_arabe_une_seule_ligne(self):
        lignes = decouper_paragraphe_arabe(
            "Bonjour tout le monde, prix : 149 DH.",
            250,
            NOM_POLICE_REPLI,
            11,
        )
        self.assertEqual(len(lignes), 1)
        self.assertEqual(
            lignes[0], "Bonjour tout le monde, prix : 149 DH."
        )

    def test_paragraphe_vide(self):
        self.assertEqual(
            decouper_paragraphe_arabe(
                "", 250, NOM_POLICE_REPLI, 11
            ),
            [""],
        )

    def test_pdf_paragraphe_ordre_logique(self):
        nom = enregistrer_police_arabe_reportlab()
        style = ParagraphStyle(
            "corps",
            fontName=nom,
            fontSize=13,
            leading=19,
            alignment=2,
        )
        tampon = io.BytesIO()
        doc = SimpleDocTemplate(
            tampon,
            pagesize=A4,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
        )
        texte = formater_paragraphe_arabe_pdf(
            self.PARAGRAPHE, A4[0] - 40 * mm, nom, 13
        )
        doc.build([Paragraph(texte, style)])
        lecteur = PdfReader(tampon)
        extrait = "\n".join(
            (page.extract_text() or "")
            for page in lecteur.pages
        )
        debut = arabic_reshaper.reshape("هذا")
        fin = arabic_reshaper.reshape("المحكمة")
        self.assertIn(debut, extrait)
        self.assertIn(fin, extrait)
        # Le debut logique apparait avant la fin logique dans
        # le texte extrait (ordre de lecture haut vers bas).
        self.assertLess(extrait.index(debut), extrait.index(fin))
        self.assertNotIn("\u2014", extrait)
        self.assertNotIn("\u2013", extrait)
