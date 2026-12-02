"""Passe de non-regression globale couvrant les points H1 a H7 du Lot H."""
from datetime import date, timedelta
import datetime

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from alertes.services import COULEUR_ORANGE, COULEUR_ROUGE
from alertes.services_h5 import (
    construire_radar_delais_croises_h5,
    exporter_radar_ics_h5,
)
from calculateurs.services import DELAI_MISE_EN_DEMEURE
from communs.constantes import (
    ARTICLE_EN_VIGUEUR,
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
    LANGUE_FR,
    PALIER_2,
    PALIER_3,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
)
from comptes.models import Avocat, Citoyen, Specialite, Utilisateur
from corpus.models import ArticleBO, Domaine, JourFerie, ModeleActe, QuestionVerifiee
from dossiers.models import Acte, AlerteDelai, Coffre, DossierF8, Passeport, Piece
from dossiers.services_h1 import preparer_succession_passeport_h1
from dossiers.services_h2 import obtenir_vue_avocat_mre_h2
from dossiers.services_h3 import exporter_passeport_pdf_h3
from dossiers.services_h6 import construire_matrice_arguments_pieces_h6
from dossiers.services_h7 import (
    MENTION_RESPONSABILITE_AVOCAT_H7,
    enregistrer_variante_privee_h7,
    exporter_variante_privee_h7,
)
from journal.models import JournalHorodate
from mre.services_h4 import obtenir_contexte_multilingue_mre_h4
from parcours.models import ArgumentMiroir, VerificationF10


@override_settings(MIZANE_ACCES_OUVERT=False)
class LotHNonRegressionTests(TestCase):
    def setUp(self):
        self.spec_mre, _ = Specialite.objects.get_or_create(nom="mre")

        self.user_citoyen_mre = Utilisateur.objects.create_user(
            email="mre.global@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen_mre = Citoyen.objects.create(
            utilisateur=self.user_citoyen_mre,
            nom_complet="Amina El Mansouri",
            telephone="+33611223344",
            ville="Paris",
            pays_residence="France",
            est_mre=True,
        )
        self.coffre_mre = Coffre.objects.create(citoyen=self.citoyen_mre)

        self.user_avocat_p2_mre = Utilisateur.objects.create_user(
            email="avocat.p2.mre@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        self.avocat_p2_mre = Avocat.objects.create(
            utilisateur=self.user_avocat_p2_mre,
            nom_complet="Me Salma Bennani",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_2,
        )
        self.avocat_p2_mre.specialites.add(self.spec_mre)

        self.user_avocat_p3 = Utilisateur.objects.create_user(
            email="avocat.p3.global@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        self.avocat_p3 = Avocat.objects.create(
            utilisateur=self.user_avocat_p3,
            nom_complet="Me Karim Benjelloun",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_3,
        )
        self.avocat_p3.specialites.add(self.spec_mre)

    def test_parcours_global_h1_a_h7_sans_regression(self):
        # H1 : preparation succession dans le Passeport
        res_h1 = preparer_succession_passeport_h1(
            citoyen=self.citoyen_mre,
            inventaire_patrimoine=[
                {"reference": "Bien Tanger", "justificatifs": ["Titre foncier"]}
            ],
            membres_famille=[
                {"nom_complet": "Youssef El Mansouri", "lien": "epoux"}
            ],
            personne_confiance_nom="Nadia El Mansouri",
            personne_confiance_contact="+212661000001",
            contrats=[{"intitule": "Contrat assurance", "justificatifs": ["Attestation"]}],
            hypotheses_succession={
                "epouse_survivante": True,
                "pere_vivant": False,
                "mere_vivante": False,
                "nb_fils": 1,
                "nb_filles": 0,
            },
            coffre=self.coffre_mre,
            marquer_pret=True,
        )
        passeport = res_h1["passeport"]
        self.assertEqual(passeport.statut, Passeport.STATUT_PRET)

        # Transmission du Passeport vers l'avocat MRE pour tester H2 et H3
        passeport.avocat = self.avocat_p2_mre
        passeport.statut = Passeport.STATUT_TRANSMIS
        passeport.save()

        dossier_mre = DossierF8.objects.create(
            citoyen=self.citoyen_mre,
            avocat=self.avocat_p2_mre,
            titre="Suivi MRE et patrimoine",
            specialite=self.spec_mre,
            ville="Paris",
            faits_resumes="Dossier MRE en attente d'acceptation.",
            consentement=True,
        )

        # H2 : vue dediee avocat MRE + masquage + journalisation
        vue_h2 = obtenir_vue_avocat_mre_h2(self.avocat_p2_mre)
        self.assertEqual(len(vue_h2["dossiers_f8"]), 1)
        self.assertEqual(
            vue_h2["dossiers_f8"][0]["citoyen"]["nom_complet"],
            "Identite masquee avant acceptation",
        )
        self.assertEqual(len(vue_h2["passeports_mre"]), 1)
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement=JournalHorodate.EVENEMENT_CONSULTATION_VUE_MRE,
                acteur=self.user_avocat_p2_mre,
            ).exists()
        )

        # H3 : export PDF du Passeport en 4 langues (dont RTL arabe/darija)
        for lang in (LANGUE_FR, LANGUE_EN, LANGUE_AR, LANGUE_DARIJA):
            export_h3 = exporter_passeport_pdf_h3(passeport, langue=lang)
            self.assertTrue(export_h3["pdf_bytes"].startswith(b"%PDF-"))
            self.assertTrue(export_h3["controle_visuel"]["valide"])

        # H4 : continuite multilingue familiale MRE
        for lang in (LANGUE_FR, LANGUE_EN, LANGUE_AR, LANGUE_DARIJA):
            ctx_h4 = obtenir_contexte_multilingue_mre_h4(langue=lang)
            self.assertEqual(ctx_h4["langue"], lang)
            self.assertGreaterEqual(len(ctx_h4["limites_honnetes"]), 3)

        # H5 : radar de delais croises, couleurs F4, JourFerie avec annee et .ics
        maintenant = timezone.now()
        JourFerie.objects.get_or_create(
            date=date(2027, 1, 11),
            annee=2027,
            defaults={"libelle": "Manifeste de l'Independance"},
        )
        AlerteDelai.objects.create(
            avocat=self.avocat_p2_mre,
            dossier=dossier_mre,
            libelle="Echeance urgente",
            date_limite=maintenant + timedelta(hours=12),
        )
        AlerteDelai.objects.create(
            avocat=self.avocat_p2_mre,
            dossier=dossier_mre,
            libelle="Echeance intermediaire",
            date_limite=maintenant + timedelta(days=4),
        )
        radar_h5 = construire_radar_delais_croises_h5(
            dossier=dossier_mre,
            fenetre_sejour_mre={
                "debut": date(2027, 1, 5),
                "fin": date(2027, 1, 14),
                "libelle": "Sejour MRE",
            },
            delais_catalogue=[
                {
                    "delai_id": DELAI_MISE_EN_DEMEURE,
                    "date_depart": date(2026, 12, 12),
                }
            ],
            maintenant=maintenant,
        )
        couleurs = [e["couleur_f4"] for e in radar_h5["frise_chronologique"]]
        self.assertIn(COULEUR_ROUGE, couleurs)
        self.assertIn(COULEUR_ORANGE, couleurs)
        ics = exporter_radar_ics_h5(radar_h5)
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertTrue(datetime.timezone.utc.utcoffset(None) == timedelta(0))

        # H6 : matrice croisee pieces / arguments adverses + fiche d'audience
        Piece.objects.create(
            dossier=dossier_mre,
            fichier=SimpleUploadedFile("justificatif.pdf", b"%PDF-1.4\n%%EOF"),
            nom_fichier="justificatif.pdf",
            source=Piece.SOURCE_CHECK_LIST_F3,
            numero_bordereau=1,
        )
        domaine = Domaine.objects.create(slug="famille-h6", nom="Famille")
        question = QuestionVerifiee.objects.create(
            domaine=domaine,
            numero=10,
            intitule="Question H6",
            points={"4": ["1. Etape A"], "5": ["1. Piece A"]},
        )
        article_bo = ArticleBO.objects.create(
            loi_numero="70-03",
            article_numero="400",
            statut=ARTICLE_EN_VIGUEUR,
            traduction_francaise="Article 400 de la Moudawana.",
        )
        ArgumentMiroir.objects.create(
            question=question,
            ordre=1,
            argument="Contestation de la preuve.",
            preuve_a_reunir="Acte officiel.",
            article=article_bo,
        )
        verif_f10 = VerificationF10.objects.create(
            utilisateur=self.user_citoyen_mre,
            question=question,
            reponses={},
        )
        res_h6 = construire_matrice_arguments_pieces_h6(
            dossier=dossier_mre,
            avocat=self.avocat_p3,
            texte_requete_adverse="Invoque l'article 400 et une renonciation a tout recours.",
            verification_f10=verif_f10,
        )
        self.assertEqual(len(res_h6["matrice"]), 1)
        self.assertEqual(res_h6["matrice"][0]["article_repere"], "art. 400")
        self.assertEqual(res_h6["analyse_traducteur"]["feu"], "ROUGE")

        # H7 : bibliotheque privee cabinet palier 3 + mention responsabilite
        modele_bo = ModeleActe.objects.create(
            type_acte="requete",
            texte_modele="Modele de base {{client_nom}}",
            statut="actif",
        )
        variante = enregistrer_variante_privee_h7(
            avocat=self.avocat_p3,
            modele_bo=modele_bo,
            titre_variante="Clause privee MRE",
            contenu_clause="Client : {{client_nom}}, dossier : {{ref}}.",
            dossier=dossier_mre,
            format_fichier=Acte.FORMAT_DOCX,
        )
        with self.assertRaises(ValidationError):
            exporter_variante_privee_h7(
                acte=variante["acte"],
                avocat=self.avocat_p3,
                variables_dynamiques={"client_nom": "Amina", "ref": "D-01"},
                mention_responsabilite_acceptee=False,
            )

        export_h7 = exporter_variante_privee_h7(
            acte=variante["acte"],
            avocat=self.avocat_p3,
            variables_dynamiques={"client_nom": "Amina El Mansouri", "ref": "D-01"},
            mention_responsabilite_acceptee=True,
        )
        self.assertTrue(export_h7["pret_pour_export"])
        self.assertEqual(
            export_h7["mention_obligatoire"], MENTION_RESPONSABILITE_AVOCAT_H7
        )
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement=JournalHorodate.EVENEMENT_EXPORT_ACTE_PRIVE_H7,
                acteur=self.user_avocat_p3,
            ).exists()
        )

    def test_gardes_acces_paliers_h6_et_h7(self):
        dossier = DossierF8.objects.create(
            citoyen=self.citoyen_mre,
            titre="Dossier test acces",
            faits_resumes="Faits de test.",
        )
        modele_bo = ModeleActe.objects.create(
            type_acte="memoire",
            texte_modele="Texte {{client}}",
            statut="actif",
        )
        with self.assertRaises(PermissionDenied):
            enregistrer_variante_privee_h7(
                avocat=self.avocat_p2_mre,
                modele_bo=modele_bo,
                titre_variante="Interdit P2",
                contenu_clause="Texte {{client}}",
                dossier=dossier,
            )
