"""Corrections du redacteur, test avocat live du 9 decembre 2026.

1a : la Requete generale (modele 2, requete/autre) affiche le
numero de dossier, la qualite de la partie, les arguments et
les moyens.
1b : le delai n'est plus duplique quand la demande saisie le
contient deja.
1c : l'avertissement arabe ne porte que sur le texte libre et
dit que les noms propres restent tels que saisis.
En-tete du cabinet : bloc prefixe a chaque acte, pre-rempli
depuis le profil avocat, modifiable, avec apercu en lecture
seule.
Export : .docx modifiable et .pdf avec mention obligatoire,
en-tete et texte de l'acte.
"""
import gzip
import importlib
import io
import json
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from docx import Document
from pypdf import PdfReader

from comptes.models import Avocat
from corpus.models import ModeleActe, ModelePersonnelAvocat
from corpus.views_redacteur import (
    BLOC_EN_TETE_CABINET,
    MENTION_EXPORT,
    _dedupliquer_delai,
)

MIGRATION_0009 = importlib.import_module(
    "corpus.migrations.0009_textes_modeles_redacteur"
)
MIGRATION_0010 = importlib.import_module(
    "corpus.migrations.0010_texte_requete_autre_redacteur"
)
TEXTE_REQUETE_AUTRE = MIGRATION_0009.TEXTES_MODELES[("requete", "autre")][0]
TEXTE_MOUDAWANA_FR, TEXTE_MOUDAWANA_AR = MIGRATION_0009.TEXTES_MODELES[
    ("requete", "moudawana")
]

EN_TETE_COMPLET = (
    "Me Sara El Fassi\n"
    "Casablanca\n"
    "Tél. : 0612345678, Courriel : avocat@test.ma\n"
    "Barreau : Casablanca\n\n"
)


class BaseRedacteurCorrections(TestCase):
    def setUp(self):
        self.url = reverse("corpus:page_redacteur")

    def _preparer(self, modele=None, **champs):
        donnees = {
            "modele": (
                str(modele.id)
                if hasattr(modele, "id")
                else (modele or "")
            ),
            "langue_modele": "fr",
            "nom": "Karim Bennis",
            "adresse": "12 rue des Fleurs, Casablanca",
            "ville": "Casablanca",
            "date": "09/12/2026",
            "objet": "loyer impaye",
            "destinataire_nom": "Youssef Alami",
            "destinataire_adresse": "5 avenue Zerktouni, Casablanca",
            "demande": "payer les loyers dus",
            "delai": "15",
            "tribunal": "Tribunal de premiere instance de Casablanca",
            "numero_dossier": "123/2026",
            "qualite_partie": "demandeur",
            "arguments": "premier argument",
            "moyens": "moyen de fond",
            "acte_adverse": "memoire adverse",
            "faits": "trois mois de loyer impayes",
            "pieces": "contrat de bail",
            "en_tete_nom": "Cabinet Test",
            "en_tete_adresse": "Casablanca",
            "en_tete_telephone": "0612345678",
            "en_tete_courriel": "cabinet@test.ma",
            "en_tete_barreau": "Casablanca",
        }
        donnees.update(champs)
        return self.client.post(self.url, donnees)

    def _creer_avocat(self, telephone="0612345678", barreau="Casablanca"):
        utilisateur = get_user_model().objects.create_user(
            email="avocat@test.ma",
            password="motdepasse-test",
            telephone=telephone,
        )
        avocat = Avocat.objects.create(
            utilisateur=utilisateur,
            nom_complet="Me Sara El Fassi",
            ville="Casablanca",
            barreau=barreau,
        )
        return utilisateur, avocat


class RequeteAutreTests(BaseRedacteurCorrections):
    def setUp(self):
        super().setUp()
        self.modele = ModeleActe.objects.create(
            type_acte="requete",
            domaine_modele="autre",
            texte_modele=TEXTE_REQUETE_AUTRE,
            statut="actif",
        )

    def test_texte_migration_0009_contient_les_variables(self):
        for variable in (
            "{numero_dossier}",
            "{qualite_partie}",
            "{arguments}",
            "{moyens}",
            "{acte_adverse}",
            "{demande}",
            "{delai}",
            "{pieces}",
            "{tribunal}",
            "{objet}",
            "{faits}",
        ):
            self.assertIn(variable, TEXTE_REQUETE_AUTRE)

    def test_migration_0010_meme_texte_que_0009(self):
        self.assertEqual(
            MIGRATION_0010.TEXTE_REQUETE_AUTRE, TEXTE_REQUETE_AUTRE
        )

    def test_migration_0010_applique_le_nouveau_texte(self):
        ancien = ModeleActe.objects.create(
            type_acte="requete",
            domaine_modele="autre",
            texte_modele="Ancien texte de la requete.",
            statut="actif",
        )
        MIGRATION_0010.appliquer_textes(apps, None)
        ancien.refresh_from_db()
        self.assertEqual(ancien.texte_modele, TEXTE_REQUETE_AUTRE)

    def test_fixture_modele_2_contient_les_variables(self):
        chemin = (
            Path(settings.BASE_DIR)
            / "fixtures"
            / "mizane-donnees.jsonl.gz"
        )
        with gzip.open(chemin, "rt", encoding="utf-8") as fichier:
            for ligne in fichier:
                objet = json.loads(ligne)
                if (
                    objet.get("model") == "corpus.modeleacte"
                    and objet.get("pk") == 2
                ):
                    texte = objet["fields"]["texte_modele"]
                    break
            else:
                self.fail("Modele 2 absent de la fixture")
        for variable in (
            "{numero_dossier}",
            "{qualite_partie}",
            "{arguments}",
            "{moyens}",
        ):
            self.assertIn(variable, texte)

    def test_requete_generee_contient_dossier_qualite_arguments_moyens(
        self,
    ):
        reponse = self._preparer(self.modele)
        self.assertEqual(reponse.status_code, 200)
        apercu = reponse.context["apercu"]
        self.assertIn("Dossier numéro : 123/2026", apercu)
        self.assertIn("Qualité de la partie : demandeur", apercu)
        self.assertIn("Arguments : premier argument", apercu)
        self.assertIn("Moyens : moyen de fond", apercu)
        self.assertIn("En réponse à : memoire adverse", apercu)
        self.assertIn("payer les loyers dus", apercu)
        self.assertNotIn("{", apercu)
        self.assertNotIn("}", apercu)


class DelaiDedupliqueTests(BaseRedacteurCorrections):
    def setUp(self):
        super().setUp()
        self.requete = ModeleActe.objects.create(
            type_acte="requete",
            domaine_modele="autre",
            texte_modele=TEXTE_REQUETE_AUTRE,
            statut="actif",
        )
        self.moudawana = ModeleActe.objects.create(
            type_acte="requete",
            domaine_modele="moudawana",
            texte_modele=TEXTE_MOUDAWANA_FR,
            texte_modele_ar=TEXTE_MOUDAWANA_AR,
            statut="actif",
        )

    def test_delai_non_duplique_quand_demande_le_contient(self):
        reponse = self._preparer(
            self.requete,
            demande="régulariser la situation dans un délai de 15 jours",
            delai="15",
        )
        apercu = reponse.context["apercu"]
        self.assertNotIn(
            "dans un délai de 15 jours, dans un délai de 15 jours",
            apercu,
        )
        self.assertEqual(apercu.count("dans un délai de 15 jours"), 1)

    def test_delai_du_champ_garde_quand_demande_differente(self):
        reponse = self._preparer(
            self.requete,
            demande="régulariser la situation dans un délai de 15 jours",
            delai="30",
        )
        apercu = reponse.context["apercu"]
        self.assertIn("dans un délai de 30 jours", apercu)
        self.assertNotIn("dans un délai de 15 jours", apercu)

    def test_dedupliquer_delai_fr_unitaire(self):
        self.assertEqual(
            _dedupliquer_delai(
                "Agir dans un délai de 15 jours, "
                "dans un délai de 15 jours."
            ),
            "Agir dans un délai de 15 jours.",
        )

    def test_dedupliquer_delai_arabe_unitaire(self):
        self.assertEqual(
            _dedupliquer_delai(
                "يجب التصرف في أجل 15 يوما، في أجل 30 يوما."
            ),
            "يجب التصرف في أجل 30 يوما.",
        )

    def test_delai_arabe_non_duplique_quand_demande_le_contient(self):
        reponse = self._preparer(
            self.moudawana,
            langue_modele="ar",
            objet="موضوع القضية",
            faits="وقائع القضية",
            arguments="الحجج",
            moyens="الوسائل",
            acte_adverse="الرد",
            demande="تسوية الوضعية في أجل 15 يوما",
            pieces="الوثائق",
            delai="15",
        )
        apercu = reponse.context["apercu"]
        self.assertEqual(apercu.count("في أجل 15 يوما"), 1)


class AvertissementArabeTests(BaseRedacteurCorrections):
    def setUp(self):
        super().setUp()
        self.moudawana = ModeleActe.objects.create(
            type_acte="requete",
            domaine_modele="moudawana",
            texte_modele=TEXTE_MOUDAWANA_FR,
            texte_modele_ar=TEXTE_MOUDAWANA_AR,
            statut="actif",
        )

    def _preparer_arabe(self, **champs):
        donnees = {
            "langue_modele": "ar",
            "objet": "موضوع القضية",
            "faits": "وقائع القضية",
            "arguments": "الحجج",
            "moyens": "الوسائل",
            "acte_adverse": "الرد",
            "demande": "تسوية الوضعية",
            "pieces": "الوثائق",
        }
        donnees.update(champs)
        return self._preparer(self.moudawana, **donnees)

    def test_pas_d_avertissement_pour_seul_nom_tribunal(self):
        # Le tribunal reste en francais (nom propre) : aucun
        # avertissement ne doit se declencher.
        reponse = self._preparer_arabe()
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.context["message"], "")

    def test_avertissement_mentionne_les_noms_propres(self):
        reponse = self._preparer_arabe(
            faits="trois mois impayes en francais"
        )
        message = reponse.context["message"]
        self.assertIn("n'est pas traduit automatiquement", message)
        self.assertIn("noms propres", message)
        self.assertIn("tels que saisis", message)
        self.assertIn("tribunal", message)


class EnTeteCabinetTests(BaseRedacteurCorrections):
    def setUp(self):
        super().setUp()
        self.modele = ModeleActe.objects.create(
            type_acte="mise_en_demeure",
            domaine_modele="autre",
            texte_modele=(
                "{ville}, le {date}\n\nDe : {nom}, {adresse}\n\n"
                "Objet : {objet}\n\nFaits : {faits}.\n\n"
                "Demande : {demande}, dans un délai de {delai} jours."
            ),
            statut="actif",
        )

    def test_en_tete_complet_prefixe_apercu(self):
        utilisateur, _avocat = self._creer_avocat()
        self.client.force_login(utilisateur)
        reponse = self._preparer(
            self.modele,
            en_tete_nom="Me Sara El Fassi",
            en_tete_adresse="Casablanca",
            en_tete_telephone="0612345678",
            en_tete_courriel="avocat@test.ma",
            en_tete_barreau="Casablanca",
        )
        apercu = reponse.context["apercu"]
        self.assertTrue(apercu.startswith(EN_TETE_COMPLET))
        self.assertIn("Karim Bennis", apercu)

    def test_en_tete_prefixe_tous_les_types(self):
        utilisateur, _avocat = self._creer_avocat()
        self.client.force_login(utilisateur)
        for type_acte in (
            "mise_en_demeure",
            "requete",
            "conclusions",
            "memoire_en_defense",
        ):
            modele = ModeleActe.objects.create(
                type_acte=type_acte,
                domaine_modele="autre",
                texte_modele="Acte pour {nom} : {objet}.",
                statut="actif",
            )
            reponse = self._preparer(
                modele,
                en_tete_nom="Me Sara El Fassi",
                en_tete_adresse="Casablanca",
                en_tete_telephone="0612345678",
                en_tete_courriel="avocat@test.ma",
                en_tete_barreau="Casablanca",
            )
            self.assertTrue(
                reponse.context["apercu"].startswith(EN_TETE_COMPLET),
                f"En-tete absent pour le type {type_acte}",
            )

    def test_en_tete_prefixe_modele_personnel(self):
        utilisateur, avocat = self._creer_avocat()
        self.client.force_login(utilisateur)
        personnel = ModelePersonnelAvocat.objects.create(
            avocat=avocat,
            titre="Ma requete",
            type_acte="requete",
            texte="Requete de {nom} : {objet}.",
        )
        reponse = self._preparer(
            modele=f"perso-{personnel.id}",
            en_tete_nom="Me Sara El Fassi",
            en_tete_adresse="Casablanca",
            en_tete_telephone="0612345678",
            en_tete_courriel="avocat@test.ma",
            en_tete_barreau="Casablanca",
        )
        apercu = reponse.context["apercu"]
        self.assertTrue(apercu.startswith(EN_TETE_COMPLET))
        self.assertIn("Requete de Karim Bennis", apercu)

    def test_en_tete_pre_rempli_depuis_profil_sur_get(self):
        utilisateur, _avocat = self._creer_avocat()
        self.client.force_login(utilisateur)
        reponse = self.client.get(self.url)
        valeurs = reponse.context["valeurs"]
        self.assertEqual(valeurs["en_tete_nom"], "Me Sara El Fassi")
        self.assertEqual(valeurs["en_tete_adresse"], "Casablanca")
        self.assertEqual(valeurs["en_tete_telephone"], "0612345678")
        self.assertEqual(valeurs["en_tete_courriel"], "avocat@test.ma")
        self.assertEqual(valeurs["en_tete_barreau"], "Casablanca")

    def test_en_tete_incomplet_signale_comme_variable_vide(self):
        utilisateur, _avocat = self._creer_avocat(
            telephone=None, barreau=""
        )
        self.client.force_login(utilisateur)
        reponse = self._preparer(
            self.modele,
            en_tete_nom="Me Sara El Fassi",
            en_tete_adresse="Casablanca",
            en_tete_telephone="",
            en_tete_courriel="avocat@test.ma",
            en_tete_barreau="",
        )
        apercu = reponse.context["apercu"]
        self.assertIn("{en_tete_telephone}", apercu)
        self.assertIn("{en_tete_barreau}", apercu)
        message = reponse.context["message"]
        self.assertIn("variables restent vides", message)
        self.assertIn("en_tete_telephone", message)
        self.assertIn("en_tete_barreau", message)

    def test_en_tete_modifiable_remplace_le_profil(self):
        utilisateur, _avocat = self._creer_avocat()
        self.client.force_login(utilisateur)
        reponse = self._preparer(
            self.modele,
            en_tete_nom="Cabinet Nouvelle Ere",
        )
        apercu = reponse.context["apercu"]
        self.assertIn("Cabinet Nouvelle Ere", apercu)
        self.assertNotIn("Me Sara El Fassi", apercu)

    def test_en_tete_vide_sans_avocat(self):
        reponse = self.client.get(self.url)
        valeurs = reponse.context["valeurs"]
        for cle in (
            "en_tete_nom",
            "en_tete_adresse",
            "en_tete_telephone",
            "en_tete_courriel",
            "en_tete_barreau",
        ):
            self.assertEqual(valeurs[cle], "")


class ApercuEnTeteTests(BaseRedacteurCorrections):
    def test_apercu_affiche_les_donnees_du_profil(self):
        utilisateur, _avocat = self._creer_avocat()
        self.client.force_login(utilisateur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Aperçu de ton en-tête")
        self.assertContains(reponse, "Me Sara El Fassi")
        self.assertContains(reponse, "0612345678")
        self.assertContains(reponse, "avocat@test.ma")
        self.assertContains(reponse, "Barreau : Casablanca")

    def test_apercu_suit_le_profil_au_rechargement(self):
        utilisateur, avocat = self._creer_avocat()
        self.client.force_login(utilisateur)
        premiere = self.client.get(self.url)
        self.assertContains(premiere, "Me Sara El Fassi")
        avocat.nom_complet = "Me Yasmine Idrissi"
        avocat.save()
        utilisateur.telephone = "0699887766"
        utilisateur.save()
        seconde = self.client.get(self.url)
        self.assertContains(seconde, "Me Yasmine Idrissi")
        self.assertContains(seconde, "0699887766")
        self.assertNotContains(seconde, "Me Sara El Fassi")
        self.assertNotContains(seconde, "0612345678")

    def test_apercu_valeur_manquante_non_renseigne(self):
        reponse = self.client.get(self.url)
        self.assertContains(reponse, "Aperçu de ton en-tête")
        self.assertContains(reponse, "Non renseigné")


class ExportActeTests(BaseRedacteurCorrections):
    def setUp(self):
        super().setUp()
        self.mise_en_demeure = ModeleActe.objects.create(
            type_acte="mise_en_demeure",
            domaine_modele="baux",
            texte_modele=(
                "{ville}, le {date}\n\nDe : {nom}, {adresse}\n\n"
                "Objet : {objet}\n\nFaits : {faits}.\n\n"
                "Demande : {demande}, dans un délai de {delai} jours.\n\n"
                "Pièces : {pieces}."
            ),
            statut="actif",
        )
        self.moudawana = ModeleActe.objects.create(
            type_acte="requete",
            domaine_modele="moudawana",
            texte_modele=TEXTE_MOUDAWANA_FR,
            texte_modele_ar=TEXTE_MOUDAWANA_AR,
            statut="actif",
        )

    def _texte_docx(self, reponse):
        document = Document(io.BytesIO(reponse.content))
        return "\n".join(p.text for p in document.paragraphs)

    def _texte_pdf(self, reponse):
        lecteur = PdfReader(io.BytesIO(reponse.content))
        self.assertGreaterEqual(len(lecteur.pages), 1)
        brut = "\n".join(
            page.extract_text() or "" for page in lecteur.pages
        )
        # L'extraction coupe les lignes : on normalise les espaces
        # avant de chercher une phrase entiere (mention, lignes).
        return " ".join(brut.split())

    def test_page_affiche_mention_avant_les_boutons(self):
        reponse = self._preparer(self.mise_en_demeure)
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode()
        self.assertIn(MENTION_EXPORT, contenu)
        self.assertIn("Télécharger en .docx", contenu)
        self.assertIn("Télécharger en .pdf", contenu)
        self.assertLess(
            contenu.index(MENTION_EXPORT),
            contenu.index("telecharger_docx"),
        )

    def test_export_docx_mise_en_demeure(self):
        reponse = self._preparer(
            self.mise_en_demeure, action="telecharger_docx"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse["Content-Type"],
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document",
        )
        self.assertIn(
            "acte-mise-en-demeure.docx",
            reponse["Content-Disposition"],
        )
        texte = self._texte_docx(reponse)
        self.assertIn("Cabinet Test", texte)
        self.assertIn("0612345678", texte)
        self.assertIn("cabinet@test.ma", texte)
        self.assertIn("Barreau : Casablanca", texte)
        self.assertIn("Karim Bennis", texte)
        self.assertIn("loyer impaye", texte)
        self.assertIn(MENTION_EXPORT, texte)

    def test_export_docx_requete_moudawana_arabe(self):
        reponse = self._preparer(
            self.moudawana,
            langue_modele="ar",
            objet="موضوع القضية",
            faits="وقائع القضية",
            arguments="الحجج",
            moyens="الوسائل",
            acte_adverse="الرد",
            demande="تسوية الوضعية",
            pieces="الوثائق",
            action="telecharger_docx",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(
            "acte-requete.docx", reponse["Content-Disposition"]
        )
        texte = self._texte_docx(reponse)
        self.assertIn("Cabinet Test", texte)
        self.assertIn("صفة الطرف", texte)
        self.assertIn("رقم الملف", texte)
        self.assertIn("123/2026", texte)
        self.assertIn(MENTION_EXPORT, texte)

    def test_export_pdf_mise_en_demeure(self):
        reponse = self._preparer(
            self.mise_en_demeure, action="telecharger_pdf"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertIn(
            "acte-mise-en-demeure.pdf",
            reponse["Content-Disposition"],
        )
        texte = self._texte_pdf(reponse)
        self.assertIn("Cabinet Test", texte)
        self.assertIn("0612345678", texte)
        self.assertIn("Barreau : Casablanca", texte)
        self.assertIn("Karim Bennis", texte)
        self.assertIn("loyer impaye", texte)
        self.assertIn(MENTION_EXPORT, texte)

    def test_export_pdf_requete_moudawana_fr(self):
        reponse = self._preparer(
            self.moudawana, action="telecharger_pdf"
        )
        self.assertEqual(reponse.status_code, 200)
        texte = self._texte_pdf(reponse)
        self.assertIn("Cabinet Test", texte)
        self.assertIn("Qualité de la partie : demandeur", texte)
        self.assertIn("Dossier numéro : 123/2026", texte)
        self.assertIn(MENTION_EXPORT, texte)

    def test_export_pdf_arabe_genere_avec_mention(self):
        reponse = self._preparer(
            self.moudawana,
            langue_modele="ar",
            objet="موضوع القضية",
            faits="وقائع القضية",
            arguments="الحجج",
            moyens="الوسائل",
            acte_adverse="الرد",
            demande="تسوية الوضعية",
            pieces="الوثائق",
            action="telecharger_pdf",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        texte = self._texte_pdf(reponse)
        self.assertIn(MENTION_EXPORT, texte)
        self.assertIn("Cabinet Test", texte)
