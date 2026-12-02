"""Tests du Mode crise MVP (paquet 4).

Livraison de dev3, integree le 21 novembre 2026 : elle passe
contre les donnees et le service corriges (persistance du
code_situation, pieces en 4 langues, evenement de journal dedie).
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from communaute.donnees_sos import (
    FICHES_SOS,
    lister_situations_crise,
    obtenir_situation_crise,
)
from communaute.models import SessionCrise
from communaute.services_crise import (
    ErreurSituationCrise,
    deposer_preuve_crise_au_coffre,
    executer_etape_crise,
    rattacher_session_crise_a_dossier_f8,
)
from comptes.models import Citoyen, Utilisateur
from corpus.models import Domaine
from dossiers.models import Coffre, Piece


MOTS_INTERDITS = ("garanti", "garantie", "garantis", "rembourse", "remboursé", "remboursée")
TIRETS_INTERDITS = ("—", "–")


class ModeCriseMvpTests(TestCase):
    def setUp(self) -> None:
        self.utilisateur = Utilisateur.objects.create_user(
            email="citoyen.crise@example.com",
            password="MotDePasseSecure123!",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.utilisateur,
            nom_complet="Citoyen Test",
        )
        self.coffre = Coffre.objects.create(
            citoyen=self.citoyen,
            nom="Coffre-fort",
        )
        self.domaine = Domaine.objects.create(
            slug="travail",
            nom="Droit du travail",
            nombre_questions=1,
            statut="actif",
        )

    def _collecter_textes_utilisateur(self, obj: object) -> list[str]:
        textes: list[str] = []
        if isinstance(obj, str):
            textes.append(obj)
        elif isinstance(obj, dict):
            for val in obj.values():
                textes.extend(self._collecter_textes_utilisateur(val))
        elif isinstance(obj, (list, tuple)):
            for item in obj:
                textes.extend(self._collecter_textes_utilisateur(item))
        return textes

    def test_mots_interdits_et_absence_tirets_cadratins(self) -> None:
        situations = lister_situations_crise(langue="fr")
        self.assertEqual(len(situations), len(FICHES_SOS))

        for lang in ("fr", "ar", "dar", "en"):
            donnees_lang = lister_situations_crise(langue=lang)
            for texte in self._collecter_textes_utilisateur(donnees_lang):
                minuscule = texte.lower()
                for mot in MOTS_INTERDITS:
                    self.assertNotIn(
                        mot,
                        minuscule,
                        f"Mot interdit '{mot}' trouvé en langue '{lang}' dans : {texte}",
                    )
                for tiret in TIRETS_INTERDITS:
                    self.assertNotIn(
                        tiret,
                        texte,
                        f"Tiret interdit '{tiret}' trouvé en langue '{lang}' dans : {texte}",
                    )

    def test_parcours_3_etapes_deterministe_et_reprise_session(self) -> None:
        etape1 = executer_etape_crise(
            utilisateur=self.utilisateur,
            etape=SessionCrise.ETAPE_1_SITUATION,
            langue="dar",
        )
        self.assertEqual(etape1["etape"], 1)
        self.assertEqual(len(etape1["situations_disponibles"]), 5)

        etape2 = executer_etape_crise(
            utilisateur=self.utilisateur,
            session_id=etape1["session_id"],
            etape=SessionCrise.ETAPE_2_INTERDITS,
            code_situation="SOS_2_LICENCIEMENT_SUR_CHAMP",
            langue="fr",
        )
        self.assertEqual(etape2["etape"], 2)
        self.assertEqual(etape2["situation"]["code"], "SOS_2_LICENCIEMENT_SUR_CHAMP")
        self.assertGreater(len(etape2["interdits_maintenant"]), 0)
        self.assertIn("texte_arabe_officiel", etape2["ancrage_officiel"])

        etape3 = executer_etape_crise(
            utilisateur=self.utilisateur,
            session_id=etape1["session_id"],
            etape=SessionCrise.ETAPE_3_PREUVES,
            pieces_cochees=["Contrat de travail"],
        )
        self.assertEqual(etape3["etape"], 3)
        self.assertEqual(etape3["pieces_cochees"], ["Contrat de travail"])
        self.assertGreater(len(etape3["pieces_a_conserver"]), 0)
        self.assertFalse(etape3["passerelles"]["transmission_f8"]["disponible"])

    def test_situation_inconnue_refusee(self) -> None:
        with self.assertRaises(ErreurSituationCrise):
            executer_etape_crise(
                utilisateur=self.utilisateur,
                etape=SessionCrise.ETAPE_2_INTERDITS,
                code_situation="SITUATION_INEXISTANTE",
            )

    def test_depot_preuve_coffre_et_rattachement_dossier_f8(self) -> None:
        res_etape2 = executer_etape_crise(
            utilisateur=self.utilisateur,
            etape=SessionCrise.ETAPE_2_INTERDITS,
            code_situation="SOS_5_COMMISSAIRE_JUSTICE",
        )
        session = SessionCrise.objects.get(pk=res_etape2["session_id"])

        fichier = SimpleUploadedFile(
            "acte_recu.pdf",
            b"%PDF-1.4 contenu test",
            content_type="application/pdf",
        )
        piece = deposer_preuve_crise_au_coffre(
            utilisateur=self.utilisateur,
            fichier=fichier,
            domaine=self.domaine,
            nature="Acte de commissaire",
            session_id=session.pk,
        )
        self.assertEqual(piece.coffre_id, self.coffre.pk)
        self.assertIsNone(piece.dossier_id)
        self.assertEqual(piece.source, Piece.SOURCE_COFFRE)
        self.assertEqual(piece.depot_coffre.domaine_id, self.domaine.pk)

        dossier = rattacher_session_crise_a_dossier_f8(
            utilisateur=self.utilisateur,
            session=session,
            titre="Réception acte commissaire de justice",
            faits_resumes="Remise d'un acte ; vérification des délais en cours.",
        )
        session.refresh_from_db()
        self.assertEqual(session.dossier_id, dossier.pk)
        self.assertEqual(dossier.citoyen_id, self.citoyen.pk)

        situation_sos1 = obtenir_situation_crise("SOS_1_CONTROLE_POLICE")
        self.assertIsNotNone(situation_sos1)
        self.assertEqual(situation_sos1["audio"]["locuteur"], "Jamal")
