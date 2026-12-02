"""Test d'integration bout-en-bout des 5 etapes (paquet 3).

Livraison de dev3 corrigee a l'integration le 21 novembre 2026 :
AlerteDelai appartient a un Avocat (champ avocat, libelle et
date_limite obligatoires), aucun monkeypatch sur
Abonnement.montant_reference ni sur les frais d'entree (les tarifs
sont configures dans les reglages et les frais citoyen valent 0),
nature de changement « modifie » (cle reelle des gabarits).
"""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from alertes.models import DetailDelai
from communs.constantes import LANGUE_DARIJA
from comptes.models import Avocat
from corpus.models import Domaine, QuestionVerifiee
from dossiers.models import AlerteDelai
from journal.models import JournalHorodate
from paiements.models import Paiement
from parcours.models import FilWhatsAppGuide, TraceEnvoiWhatsAppGuide
from parcours.services_whatsapp_guide import (
    EVENEMENT_WHATSAPP_SIMULE,
    PasserelleWhatsAppSimulation,
    executer_parcours_complet_simulation,
)

Utilisateur = get_user_model()


class ParcoursWhatsAppGuideCompletTests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="guide.complet@mizane.ma",
            password="MotDePasseTest123!",
            telephone="+212611223344",
        )
        self.domaine = Domaine.objects.create(
            nom="Droit du travail",
            slug="droit-du-travail",
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=1,
            intitule="Delai de recours en matiere sociale",
            points={
                "1": {"fr": "Faits", "ar": "وقائع", "dar": "Lwa9i3", "en": "Facts"},
                "4": {"fr": "1. Depot", "ar": "1. ايداع", "dar": "1. Dfi3", "en": "1. Filing"},
                "5": {"fr": "1. Contrat", "ar": "1. عقد", "dar": "1. Contrat", "en": "1. Contract"},
                "6": {"fr": "90 jours", "ar": "90 يوما", "dar": "90 yum", "en": "90 days"},
            },
        )
        self.arbre_test = {
            "racine": {
                "id": "q_racine",
                "options": {
                    "travail": {
                        "questions_cibles": [("droit-du-travail", 1)],
                        "suivant": None,
                    }
                },
            }
        }

        utilisateur_avocat = Utilisateur.objects.create_user(
            email="avocat.delai@mizane.ma",
            password="MotDePasseTest123!",
        )
        avocat = Avocat.objects.create(
            utilisateur=utilisateur_avocat,
            nom_complet="Maitre Test Delai",
            ville="Casablanca",
            barreau="Casablanca",
        )
        alerte = AlerteDelai.objects.create(
            avocat=avocat,
            libelle="Recours social",
            date_limite=timezone.now() + timedelta(days=30),
        )
        self.detail_delai = DetailDelai.objects.create(
            alerte=alerte,
            type_delai="recours",
            date_depart=date.today(),
            duree_jours=30,
            date_limite_saisie=date.today() + timedelta(days=30),
            reporte=False,
            mention_report="",
        )

    def test_execution_5_etapes_en_darija_avec_especes_et_journal(self):
        passerelle = PasserelleWhatsAppSimulation()
        resultat = executer_parcours_complet_simulation(
            utilisateur=self.utilisateur,
            passerelle=passerelle,
            choix_langue="3",
            arbre=self.arbre_test,
            reponses_e1={"q_racine": "travail"},
            detail_delai=self.detail_delai,
            alerte_ctx={
                "nom_domaine": self.domaine.nom,
                "nature_changement": "modifie",
                "articles_touches": ["6"],
                "url_texte_officiel": "https://www.sgg.gov.ma/bo",
                "url_avant_apres": "",
            },
            type_abonnement="citoyen_mensuel",
        )

        fil = resultat["fil"]
        fil.refresh_from_db()
        self.assertEqual(fil.langue, LANGUE_DARIJA)
        self.assertEqual(fil.domaine, self.domaine)
        self.assertEqual(fil.statut, FilWhatsAppGuide.STATUT_TERMINE)

        self.assertEqual(len(passerelle.envois), 5)
        self.assertEqual(
            TraceEnvoiWhatsAppGuide.objects.filter(fil=fil).count(), 5
        )

        paiement = Paiement.objects.filter(utilisateur=self.utilisateur).first()
        self.assertIsNotNone(paiement)
        self.assertEqual(paiement.moyen, "especes")
        self.assertTrue(paiement.code_reference_agent)

        entree_journal = JournalHorodate.objects.filter(
            evenement=EVENEMENT_WHATSAPP_SIMULE,
            acteur=self.utilisateur,
        ).first()
        self.assertIsNotNone(entree_journal)
        self.assertIsNotNone(entree_journal.cree_le)
