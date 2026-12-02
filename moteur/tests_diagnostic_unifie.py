"""Tests du moteur de diagnostic unifie (paquet 2).

Les services branches (qualification E1, parcours, delais, frais,
jauge) sont mockes aux frontieres du module : ces tests verifient
l'orchestration, la session reprenable et les gardes, pas les
services eux-memes (couverts par leurs propres suites).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from comptes.models import Citoyen
from corpus.models import ArticleBO, Domaine, QuestionVerifiee
from dossiers.models import DossierF8
from moteur.models import SessionDiagnostic
from moteur.services_diagnostic_unifie import executer_diagnostic_unifie


class DiagnosticUnifieTests(TestCase):
    def setUp(self) -> None:
        User = get_user_model()
        self.utilisateur = User.objects.create_user(
            email="citoyen_test@exemple.ma",
            password="password123",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.utilisateur,
            nom_complet="Citoyen Test",
        )
        self.domaine = Domaine.objects.create(
            slug="famille",
            nom="Droit de la famille",
            nombre_questions=1,
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Question de test",
            points={
                "1": {"fr": "Fait établi."},
                "4": {"fr": "1. Étape une. 2. Étape deux."},
                "5": {"fr": "Pièce A ; Pièce B"},
                "6": {"fr": "Délai légal de 15 jours."},
            },
        )
        self.article_bo = ArticleBO.objects.create(
            loi_numero="70-03",
            article_numero="400",
            texte_arabe="نص المادة",
            traduction_francaise="Traduction article 400",
            bo_numero="5184",
            statut="en_vigueur",
        )
        self.question.articles.add(self.article_bo)
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            titre="Dossier de test",
            faits_resumes="Faits de test",
        )

    def test_reprise_session_et_rattachement_orientation(self) -> None:
        with patch(
            "moteur.services_diagnostic_unifie.qualifier_par_arbre_e1",
            return_value={"statut": "oriente", "questions": [self.question]},
        ), patch(
            "moteur.services_diagnostic_unifie.contenu_parcours",
            return_value={"faits": ["Fait établi."], "etapes": ["Étape une", "Étape deux"]},
        ):
            res1 = executer_diagnostic_unifie(
                utilisateur=self.utilisateur,
                reponses={"racine": "famille"},
                persister_session=True,
                domaine=self.domaine,
            )

        self.assertIsNotNone(res1.session_id)
        session = SessionDiagnostic.objects.get(pk=res1.session_id)
        self.assertEqual(session.question_id, self.question.pk)
        self.assertEqual(session.domaine_id, self.domaine.pk)
        self.assertEqual(session.statut, SessionDiagnostic.STATUT_ORIENTE)

        with patch(
            "moteur.services_diagnostic_unifie.qualifier_par_arbre_e1",
            return_value={"statut": "oriente", "questions": [self.question]},
        ), patch(
            "moteur.services_diagnostic_unifie.contenu_parcours",
            return_value={"faits": ["Fait établi."], "etapes": ["Étape une", "Étape deux"]},
        ):
            res2 = executer_diagnostic_unifie(
                utilisateur=self.utilisateur,
                question=self.question,
                nouvelles_reponses={"famille_motif": "divorce"},
                persister_session=True,
            )

        self.assertEqual(res2.session_id, res1.session_id)
        self.assertEqual(
            res2.reponses,
            {"racine": "famille", "famille_motif": "divorce"},
        )

    def test_orientation_vers_parcours_complet_sans_question_entree(self) -> None:
        parcours_attendu = {
            "faits": ["Fait établi."],
            "etapes": ["Étape une", "Étape deux"],
            "pieces": ["Pièce A", "Pièce B"],
            "delais": ["Délai légal de 15 jours."],
        }
        with patch(
            "moteur.services_diagnostic_unifie.qualifier_par_arbre_e1",
            return_value={"statut": "oriente", "questions": [self.question]},
        ), patch(
            "moteur.services_diagnostic_unifie.contenu_parcours",
            return_value=parcours_attendu,
        ) as mock_parcours:
            res = executer_diagnostic_unifie(
                reponses={"racine": "famille"},
                langue="fr",
            )

        mock_parcours.assert_called_once_with(self.question, langue="fr")
        self.assertEqual(res.question_active, self.question)
        self.assertEqual(res.question_numero, 1)
        self.assertEqual(res.parcours, parcours_attendu)

    def test_jauge_avec_citoyen_et_garde_utilisateur_seul(self) -> None:
        with patch(
            "moteur.services_diagnostic_unifie.qualifier_par_arbre_e1",
            return_value={"statut": "oriente", "questions": [self.question]},
        ), patch(
            "moteur.services_diagnostic_unifie.contenu_parcours",
            return_value={},
        ), patch(
            "moteur.services_diagnostic_unifie.calculer_jauge_pret_a_plaider_e2",
            return_value={"score": 70},
        ) as mock_jauge:
            res_citoyen = executer_diagnostic_unifie(
                citoyen=self.citoyen,
                question=self.question,
                dossier=self.dossier,
            )
            self.assertEqual(res_citoyen.jauge_e2, {"score": 70})
            mock_jauge.assert_called_once_with(
                self.citoyen,
                self.question,
                dossier=self.dossier,
                langue="fr",
            )

            res_utilisateur_seul = executer_diagnostic_unifie(
                utilisateur=self.utilisateur,
                question=self.question,
                dossier=self.dossier,
            )
            self.assertIsNone(res_utilisateur_seul.jauge_e2)

    def test_echeance_tombant_un_samedi_via_calculer_date_limite(self) -> None:
        # 2026-11-21 est un samedi : +0 jour -> samedi reporté au lundi 2026-11-23
        samedi = date(2026, 11, 21)
        lundi_reporte = date(2026, 11, 23)

        with patch(
            "moteur.services_diagnostic_unifie.qualifier_par_arbre_e1",
            return_value={"statut": "en_cours", "questions": []},
        ), patch(
            "moteur.services_diagnostic_unifie.calculer_date_limite",
            return_value=(samedi, lundi_reporte, True, "Reporté au premier jour ouvrable"),
        ), patch(
            "moteur.services_diagnostic_unifie.couleur_delai",
            return_value="vert",
        ):
            res = executer_diagnostic_unifie(
                reponses={},
                date_depart=samedi,
                delais_jours=[("Délai initial", 0)],
            )

        self.assertEqual(len(res.echeances), 1)
        echeance = res.echeances[0]
        self.assertEqual(echeance["calculee"], samedi)
        self.assertEqual(echeance["retenue"], lundi_reporte)
        self.assertTrue(echeance["reporte"])
        self.assertEqual(echeance["mention"], "Reporté au premier jour ouvrable")
        self.assertEqual(echeance["couleur"], "vert")
        self.assertNotIn("resolu", echeance)
        self.assertNotIn("ouvrable", echeance)

    def test_frais_sur_reference_du_catalogue(self) -> None:
        etapes = [
            {
                "code_etape": "acte_1",
                "montant_dh": Decimal("200.00"),
                "reference_bo": {
                    "loi_numero": "70-03",
                    "article_numero": "400",
                    "bo_numero": "5184",
                },
            }
        ]
        with patch(
            "moteur.services_diagnostic_unifie.qualifier_par_arbre_e1",
            return_value={"statut": "en_cours", "questions": []},
        ), patch(
            "moteur.services_diagnostic_unifie.simuler_frais_procedure",
            return_value={"total": Decimal("200.00"), "devise": "MAD"},
        ) as mock_frais, patch(
            "moteur.services_diagnostic_unifie._article_bo_verifie",
            return_value=self.article_bo,
        ):
            res = executer_diagnostic_unifie(
                reponses={},
                question=self.question,
                etapes_config=etapes,
                langue="fr",
            )

        mock_frais.assert_called_once_with(etapes, langue="fr")
        self.assertEqual(res.frais_procedure, {"total": Decimal("200.00"), "devise": "MAD"})
        self.assertIn(self.article_bo, res.articles_bo_verifies)
        self.assertNotIn("callable", res.passerelle_f8)
