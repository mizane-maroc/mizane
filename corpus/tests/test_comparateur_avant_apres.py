"""Tests du comparateur avant-apres (paquet dev3 n 5).

Cas reel : loi 65-00 dans l'etat de la loi 27-22 (BO 7147 bis) :
article 3 abroge ; articles 2, 4 et 118 modifies ; articles 116,
117, 119, 120 et 121 remplaces. Dans le pipeline de veille reel,
un article remplace par un nouveau texte est une nature MODIFIE
(les seules natures emises sont AJOUTE, MODIFIE et ABROGE, en
majuscules dans la veille et dans diff_details).
"""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from communs.constantes import LANGUE_AR, LANGUE_DARIJA, LANGUE_EN, LANGUE_FR
from comptes.models import Citoyen
from corpus.models import AbonnementDomaineVeille, ArticleBO, Domaine, VeilleBO
from corpus.services_comparateur import (
    ErreurLibelleComparateurInterdit,
    construire_comparaison_avant_apres,
    nettoyer_texte_comparateur,
)
from dossiers.models import DossierF8

Utilisateur = get_user_model()


class ComparateurAvantApresTests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="comparateur.citoyen@mizane.ma",
            password="MotDePasseSecurise123!",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.utilisateur,
            nom_complet="Salma Bennani",
        )
        self.domaine = Domaine.objects.create(
            nom="Assurance maladie obligatoire",
            slug="assurance-maladie-65-00",
        )
        AbonnementDomaineVeille.objects.create(
            utilisateur=self.utilisateur,
            domaine=self.domaine,
            actif=True,
        )

    def _creer_article_et_veille(
        self,
        *,
        numero: str,
        texte_avant: str,
        texte_apres: str,
        nature: str,
        statut: str = "publie",
        avis_avocat: bool = True,
    ):
        article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="65-00",
            loi_nom="Code de la couverture medicale de base",
            article_numero=numero,
            texte_arabe=texte_apres if nature != "ABROGE" else texte_avant,
            bo_numero="7147 bis",
            bo_date=date(2022, 12, 1),
        )
        veille = VeilleBO.objects.create(
            domaine=self.domaine,
            article=article,
            bo_numero_detecte="7147 bis",
            bo_date_source=date(2022, 12, 1),
            loi_numero="65-00",
            article_numero=numero,
            nature_changement=nature,
            texte_arabe_nouveau=texte_apres,
            diff_details={
                "nature": nature,
                "ancien_texte_arabe": texte_avant,
                "nouveau_texte_arabe": texte_apres,
            },
            avis_avocat_recu=avis_avocat,
            statut=statut,
        )
        return article, veille

    def test_rien_visible_avant_validation_et_publication(self):
        _, veille_brouillon = self._creer_article_et_veille(
            numero="2",
            texte_avant="النص القديم للمادة 2",
            texte_apres="النص الجديد للمادة 2",
            nature="MODIFIE",
            statut="brouillon",
            avis_avocat=True,
        )
        self.assertIsNone(construire_comparaison_avant_apres(veille=veille_brouillon))

        _, veille_sans_avis = self._creer_article_et_veille(
            numero="4",
            texte_avant="النص القديم للمادة 4",
            texte_apres="النص الجديد للمادة 4",
            nature="MODIFIE",
            statut="publie",
            avis_avocat=False,
        )
        self.assertIsNone(construire_comparaison_avant_apres(veille=veille_sans_avis))

    def test_termes_garanti_et_rembourse_interdits(self):
        with self.assertRaises(ErreurLibelleComparateurInterdit):
            nettoyer_texte_comparateur("Resultat garanti pour ce recours.")
        with self.assertRaises(ErreurLibelleComparateurInterdit):
            nettoyer_texte_comparateur("Montant rembourse sous conditions.")

    def test_textes_officiels_affiches_tels_quels(self):
        """Regression : un texte officiel contient legitimement
        des annees, et la traduction d'un texte de couverture
        medicale le mot « remboursement ». Ni l'un ni l'autre ne
        doivent bloquer ni alterer l'affichage : les controles ne
        portent que sur les libelles de la plateforme."""
        _, veille = self._creer_article_et_veille(
            numero="118",
            texte_avant="احكام صادرة سنة 2002 في شان التعويض",
            texte_apres="احكام صادرة سنة 2022 في شان التعويض",
            nature="MODIFIE",
        )
        veille.traduction_fr_nouvelle = (
            "Le remboursement des frais engages suit le bareme en vigueur."
        )
        veille.save(update_fields=["traduction_fr_nouvelle"])
        comp = construire_comparaison_avant_apres(veille=veille)
        self.assertIsNotNone(comp)
        self.assertEqual(comp["texte_avant_arabe"], "احكام صادرة سنة 2002 في شان التعويض")
        self.assertEqual(comp["texte_apres_arabe"], "احكام صادرة سنة 2022 في شان التعويض")
        self.assertEqual(
            comp["traduction_francaise_apres"],
            "Le remboursement des frais engages suit le bareme en vigueur.",
        )
        self.assertTrue(comp["segments_diff"])

    def test_cas_reels_loi_65_00_etat_loi_27_22_bo_7147_bis(self):
        # Article 3 abroge
        _, veille_art3 = self._creer_article_et_veille(
            numero="3",
            texte_avant="احكام المادة 3 قبل النسخ",
            texte_apres="",
            nature="ABROGE",
        )
        comp_art3 = construire_comparaison_avant_apres(
            veille=veille_art3, utilisateur=self.utilisateur, langue=LANGUE_FR
        )
        self.assertEqual(comp_art3["nature_changement"], "abroge")
        self.assertEqual(comp_art3["bo_numero"], "7147 bis")
        self.assertTrue(comp_art3["texte_avant_arabe"])
        self.assertEqual(comp_art3["parametres_changes"], [])
        self.assertIn("theme", comp_art3["phrase_correspondance"].lower())

        # Articles 2, 4 et 118 modifies
        for num in ("2", "4", "118"):
            _, veille_mod = self._creer_article_et_veille(
                numero=num,
                texte_avant=f"نص قديم للمادة {num}",
                texte_apres=f"نص معدل للمادة {num}",
                nature="MODIFIE",
            )
            comp_mod = construire_comparaison_avant_apres(veille=veille_mod)
            self.assertEqual(comp_mod["nature_changement"], "modifie")
            self.assertEqual(comp_mod["bo_numero"], "7147 bis")

        # Articles 116, 117, 119, 120 et 121 remplaces par la loi
        # 27-22 : nature MODIFIE dans le pipeline reel.
        dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            titre="Suivi couverture sociale 65-00",
            faits_resumes="Dossier lie aux dispositions de la loi 65-00.",
            textes_applicables=[],
        )
        for num in ("116", "117", "119", "120", "121"):
            art, veille_remp = self._creer_article_et_veille(
                numero=num,
                texte_avant=f"نص سابق للمادة {num}",
                texte_apres=f"نص مستبدل للمادة {num}",
                nature="MODIFIE",
            )
            dossier.textes_applicables = [art.pk]
            dossier.save(update_fields=["textes_applicables"])
            for lg in (LANGUE_FR, LANGUE_AR, LANGUE_DARIJA, LANGUE_EN):
                comp = construire_comparaison_avant_apres(
                    veille=veille_remp,
                    utilisateur=self.utilisateur,
                    dossier=dossier,
                    langue=lg,
                )
                self.assertEqual(comp["nature_changement"], "modifie")
                self.assertIsNotNone(comp["phrase_correspondance"])
