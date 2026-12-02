"""Tests d'adaptation aux conventions de la section 0 (paquet 3).

Livraison de dev3, integree telle quelle le 21 novembre 2026 :
Citoyen dans comptes (utilisateur + nom_complet), DossierF8 sans
champ domaine, QuestionVerifiee.texte_point, JournalHorodate sans
attribut horodate_le.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase

from communs.constantes import LANGUE_DARIJA
from comptes.models import Citoyen
from corpus.models import Domaine, QuestionVerifiee
from dossiers.models import DossierF8
from journal.models import JournalHorodate
from parcours.models import FilWhatsAppGuide
from parcours.services_whatsapp_guide import (
    EVENEMENT_WHATSAPP_SIMULE,
    PasserelleWhatsAppSimulation,
    enregistrer_evenement_journal,
    obtenir_ou_reprendre_fil,
    traiter_etape_whatsapp,
)

Utilisateur = get_user_model()


class AdaptationConventionsSection0Tests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            email="citoyen.section0@mizane.ma",
            password="MotDePasseSecurise123!",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.utilisateur,
            nom_complet="Youssef El Mansouri",
        )
        self.domaine = Domaine.objects.create(
            nom="Droit civil",
            slug="droit-civil",
        )
        self.dossier_f8 = DossierF8.objects.create(
            citoyen=self.citoyen,
            titre="Litige contractuel locatif",
            faits_resumes="Contrat de bail et mise en demeure non suivie d effet.",
            textes_applicables=[],
        )
        self.question = QuestionVerifiee.objects.create(
            domaine=self.domaine,
            numero=10,
            intitule="Action en execution d obligation",
            points={
                "1": {
                    "fr": "Faits verifies du dossier",
                    "ar": "الوقائع الموثقة",
                    "dar": "Lwa9i3 lli mverifyin",
                    "en": "Verified case facts",
                },
                "4": {
                    "fr": "1. Verification du contrat\n2. Depot de la requete",
                    "ar": "1. التحقق من العقد\n2. ايداع المقال",
                    "dar": "1. Nchofo l contrat\n2. Nhtto ttalab",
                    "en": "1. Contract check\n2. Filing request",
                },
                "5": {
                    "fr": "1. Contrat signe\n2. Piece d identite",
                    "ar": "1. العقد الموقع\n2. بطاقة التعريف",
                    "dar": "1. Contrat msini\n2. La carte nationale",
                    "en": "1. Signed contract\n2. ID document",
                },
                "6": {
                    "fr": "30 jours ouvrables",
                    "ar": "30 يوما",
                    "dar": "30 youm",
                    "en": "30 days",
                },
            },
        )

    def test_conventions_citoyen_dossier_f8_question_et_journal(self):
        # Convention reelle du projet : Utilisateur herite de
        # AbstractUser avec username = None et USERNAME_FIELD sur le
        # courriel ; il n'existe aucun champ username en base.
        # (L'assertion hasattr de la livraison initiale etait fausse
        # contre le modele reel, corrigee a l'integration.)
        from django.core.exceptions import FieldDoesNotExist

        self.assertEqual(Utilisateur.USERNAME_FIELD, "email")
        with self.assertRaises(FieldDoesNotExist):
            Utilisateur._meta.get_field("username")
        self.assertFalse(hasattr(self.dossier_f8, "domaine"))
        self.assertFalse(hasattr(JournalHorodate, "horodate_le"))

        texte_point_5, _ = self.question.texte_point(5, LANGUE_DARIJA)
        self.assertIn("contrat", texte_point_5.lower())

        passerelle = PasserelleWhatsAppSimulation()
        fil = obtenir_ou_reprendre_fil(self.utilisateur, langue=LANGUE_DARIJA)
        traiter_etape_whatsapp(fil, LANGUE_DARIJA, passerelle)

        entree = enregistrer_evenement_journal(
            evenement=EVENEMENT_WHATSAPP_SIMULE,
            acteur=self.utilisateur,
            details={"fil_id": fil.pk, "langue": LANGUE_DARIJA},
            dossier=self.dossier_f8,
        )
        self.assertEqual(entree.acteur, self.utilisateur)
        self.assertEqual(entree.dossier, self.dossier_f8)
        self.assertIsNotNone(entree.cree_le)
        self.assertEqual(
            FilWhatsAppGuide.objects.filter(utilisateur=self.utilisateur).count(),
            1,
        )
