from unittest.mock import MagicMock, patch

from django.test import TestCase
from django.utils import timezone

from comptes.models import Citoyen, Utilisateur
from corpus.models import ArticleBO, Domaine, VeilleBO
from dossiers.gabarits_alerte_impact import (
    ErreurLibelleAlerteInterdit,
    construire_libelles_4_langues,
    valider_libelle_deterministe,
)
from dossiers.models import DossierF8
from dossiers.models_alertes_impact import AlerteImpactDossier
from dossiers.services_alerte_impact import (
    PublicationNonValideeError,
    basculer_suivi_domaine_veille,
    emettre_alertes_impact_veille_bo,
)


class TestsAlerteImpactDossier(TestCase):
    def setUp(self):
        self.domaine_lie = Domaine.objects.create(
            nom="Droit du travail", slug="droit-travail"
        )
        self.domaine_autre = Domaine.objects.create(
            nom="Droit commercial", slug="droit-commercial"
        )
        self.article_lie = ArticleBO.objects.create(
            domaine=self.domaine_lie,
            article_numero="12",
            loi_numero="65-99",
        )

        self.user_dossier = Utilisateur.objects.create(
            email="dossier@example.com", langue_preferee="fr"
        )
        self.citoyen_dossier = Citoyen.objects.create(
            utilisateur=self.user_dossier
        )
        self.dossier_actif = DossierF8.objects.create(
            citoyen=self.citoyen_dossier,
            statut="nouveau",
            titre="Dossier contrat de travail",
            faits_resumes="Faits relatifs a l'article 12.",
            textes_applicables=[self.article_lie.pk],
        )

        self.user_suivi = Utilisateur.objects.create(
            email="suivi@example.com", langue_preferee="dar"
        )
        basculer_suivi_domaine_veille(
            utilisateur=self.user_suivi,
            domaine=self.domaine_lie,
            actif=True,
        )

        self.user_sans_lien = Utilisateur.objects.create(
            email="autre@example.com", langue_preferee="ar"
        )

    def _creer_veille(
        self, statut="brouillon", avis_avocat_recu=False, critique=False
    ):
        return VeilleBO.objects.create(
            domaine=self.domaine_lie,
            article=self.article_lie,
            article_numero="12",
            statut=statut,
            avis_avocat_recu=avis_avocat_recu,
            est_critique=critique,
            diff_details={"nature": "MODIFIE"},
        )

    def test_non_emission_avant_validation(self):
        v1 = self._creer_veille(statut="brouillon", avis_avocat_recu=True)
        with self.assertRaises(PublicationNonValideeError):
            emettre_alertes_impact_veille_bo(v1)

        v2 = self._creer_veille(statut="publie", avis_avocat_recu=False)
        with self.assertRaises(PublicationNonValideeError):
            emettre_alertes_impact_veille_bo(v2)

        self.assertEqual(AlerteImpactDossier.objects.count(), 0)

    def test_deduplication_dossier_et_suivi_et_exclusion_non_lies(self):
        basculer_suivi_domaine_veille(
            utilisateur=self.user_dossier,
            domaine=self.domaine_lie,
            actif=True,
            dossier=self.dossier_actif,
        )
        veille = self._creer_veille(statut="publie", avis_avocat_recu=True)

        alertes = emettre_alertes_impact_veille_bo(veille)

        self.assertEqual(len(alertes), 2)
        alerte_dossier = AlerteImpactDossier.objects.get(
            utilisateur=self.user_dossier, veille_bo=veille
        )
        self.assertTrue(alerte_dossier.declenchee_par_dossier)
        self.assertTrue(alerte_dossier.declenchee_par_suivi)
        self.assertEqual(alerte_dossier.dossier_id, self.dossier_actif.pk)
        self.assertEqual(alerte_dossier.url_avant_apres, "")
        self.assertFalse(
            AlerteImpactDossier.objects.filter(
                utilisateur=self.user_sans_lien
            ).exists()
        )

    def test_quatre_langues_sans_cadratin_et_controle_anti_motifs(self):
        titres, corps = construire_libelles_4_langues(
            nom_domaine="Droit du travail",
            nature_changement="modifie",
            articles_touches=["12"],
            url_texte_officiel="",
            url_avant_apres="",
        )
        for langue in ("fr", "ar", "dar", "en"):
            self.assertIn(langue, titres)
            self.assertIn(langue, corps)
            self.assertNotIn("—", titres[langue])
            valider_libelle_deterministe(titres[langue])
            valider_libelle_deterministe(corps[langue])

        alerte_dar = AlerteImpactDossier.objects.create(
            utilisateur=self.user_suivi,
            domaine=self.domaine_lie,
            veille_bo=self._creer_veille(
                statut="publie", avis_avocat_recu=True
            ),
            articles_touches=["12"],
            nature_changement="modifie",
            langue_affichage="dar",
            titre_par_langue=titres,
            corps_par_langue=corps,
            horodatee_le=timezone.now(),
        )
        self.assertEqual(alerte_dar.titre_actif(), titres["dar"])

        with self.assertRaises(ErreurLibelleAlerteInterdit):
            valider_libelle_deterministe("Vous allez gagner ce dossier")

    @patch("dossiers.services_alerte_impact._journaliser_evenement")
    def test_sms_uniquement_si_critique_et_horodatage_et_sans_celery(
        self, mock_journal
    ):
        courriel_fn = MagicMock()
        sms_fn = MagicMock()

        veille_normale = self._creer_veille(
            statut="publie", avis_avocat_recu=True, critique=False
        )
        emettre_alertes_impact_veille_bo(
            veille_normale,
            envoyer_courriel_fn=courriel_fn,
            envoyer_sms_fn=sms_fn,
        )
        self.assertEqual(courriel_fn.call_count, 2)
        self.assertEqual(sms_fn.call_count, 0)

        courriel_fn.reset_mock()
        sms_fn.reset_mock()

        veille_critique = self._creer_veille(
            statut="publie", avis_avocat_recu=True, critique=True
        )
        emettre_alertes_impact_veille_bo(
            veille_critique,
            envoyer_courriel_fn=courriel_fn,
            envoyer_sms_fn=sms_fn,
        )
        self.assertEqual(courriel_fn.call_count, 2)
        self.assertEqual(sms_fn.call_count, 2)

        alerte = AlerteImpactDossier.objects.filter(
            veille_bo=veille_critique
        ).first()
        self.assertIsNotNone(alerte.horodatee_le)
        iso = alerte.horodatage_utc_iso()
        self.assertTrue(iso.endswith("+00:00") or iso.endswith("Z"))
        self.assertTrue(mock_journal.called)

    def test_lien_officiel_avec_annee_bo_ne_bloque_pas_les_libelles(self):
        # Regression (passe complete du 21 nov. 2026) : l'URL
        # officielle contient l'annee du BO, que le controle Miroir
        # prend pour une date promise. Les libelles doivent etre
        # valides sans les liens, et le lien doit figurer au corps.
        url = (
            "https://www.sgg.gov.ma/BO/AR/3111/2026/"
            "BO_7485_Ar.pdf"
        )
        titres, corps = construire_libelles_4_langues(
            nom_domaine="Droit du travail",
            nature_changement="modifie",
            articles_touches=["12"],
            url_texte_officiel=url,
            url_avant_apres="",
        )
        for langue in ("fr", "ar", "dar", "en"):
            self.assertIn(url, corps[langue])

    @patch("dossiers.services_alerte_impact._journaliser_evenement")
    def test_regroupement_meme_domaine_et_bo_numero_ancrage_premiere_ligne_et_relance(
        self, mock_journal
    ):
        article_deux = ArticleBO.objects.create(
            domaine=self.domaine_lie,
            article_numero="14",
            loi_numero="65-99",
        )

        ligne_1 = VeilleBO.objects.create(
            domaine=self.domaine_lie,
            article=self.article_lie,
            article_numero="12",
            bo_numero_detecte="7125",
            statut="publie",
            avis_avocat_recu=True,
            est_critique=False,
            diff_details={"nature": "MODIFIE"},
        )
        ligne_2 = VeilleBO.objects.create(
            domaine=self.domaine_lie,
            article=article_deux,
            article_numero="14",
            bo_numero_detecte="7125",
            statut="publie",
            avis_avocat_recu=True,
            est_critique=False,
            diff_details={"nature": "MODIFIE"},
        )

        alertes_premiere_passe = emettre_alertes_impact_veille_bo(ligne_2)
        self.assertEqual(len(alertes_premiere_passe), 2)

        # Une seule alerte par utilisateur, ancree sur ligne_1, avec articles fusionnes
        alertes_db = AlerteImpactDossier.objects.filter(
            domaine=self.domaine_lie
        )
        self.assertEqual(alertes_db.count(), 2)
        for alerte in alertes_db:
            self.assertEqual(alerte.veille_bo_id, ligne_1.pk)
            self.assertEqual(alerte.articles_touches, ["12", "14"])

        # Relance sur ligne_1 ou ligne_2 : zero doublon
        alertes_relance = emettre_alertes_impact_veille_bo(ligne_1)
        self.assertEqual(len(alertes_relance), 0)
        self.assertEqual(
            AlerteImpactDossier.objects.filter(
                domaine=self.domaine_lie
            ).count(),
            2,
        )
