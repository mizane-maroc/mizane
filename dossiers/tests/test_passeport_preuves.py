"""Suite de tests du Passeport de preuves (Paquet dev3 n° 6)."""

import datetime
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from comptes.models import Avocat, Citoyen, Utilisateur
from corpus.models import Domaine
from dossiers.donnees_categories_preuves import (
    STATUT_A_VERIFIER_OU_A_COMPLETER,
    STATUT_MANQUANTE,
    STATUT_PRESENTE,
    STATUTS_FIXES,
    extraire_categories_attendues,
)
from dossiers.models_passeport_preuves import (
    FaitChronologique,
    PasseportPreuves,
    PiecePasseport,
)
from dossiers.models import Coffre, DossierF8, Passeport, Piece
from dossiers.services_passeport_preuves import (
    cartographier_pieces_passeport,
    creer_passeport_preuves,
    enregistrer_fait_chronologique,
    obtenir_chronologie_ordonnee,
    rattacher_piece_au_fait,
    transmettre_passeport_preuves_f8,
    verser_vers_dossier_f8,
)
from journal.models import JournalHorodate


class PasseportPreuvesTests(TestCase):
    def setUp(self):
        self.user = Utilisateur.objects.create_user(
            email="citoyen.preuves@example.com",
            password="MotDePasseRobust123!",
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user,
            nom_complet="Youssef El Mansouri",
        )
        self.domaine = Domaine.objects.create(nom="Droit civil")
        self.coffre = Coffre.objects.create(citoyen=self.citoyen)
        self.piece_1 = Piece.objects.create(
            coffre=self.coffre,
            nom_fichier="contrat_bail.pdf",
            nature="Contrat",
            source=Piece.SOURCE_COFFRE,
        )
        self.piece_2 = Piece.objects.create(
            coffre=self.coffre,
            nom_fichier="quittance_loyer.pdf",
            nature="Quittance",
            source=Piece.SOURCE_COFFRE,
        )

    def test_absence_collision_avec_passeport_mre(self):
        passeport_mre = Passeport.objects.create(citoyen=self.citoyen)
        passeport_preuves = creer_passeport_preuves(
            citoyen=self.citoyen,
            titre="Chronologie litige bail",
            type_situation="litige_civil_general",
            domaine=self.domaine,
        )
        self.assertIsInstance(passeport_mre, Passeport)
        self.assertIsInstance(passeport_preuves, PasseportPreuves)
        self.assertIn("citoyen", PasseportPreuves.DONNEES_PERSONNELLES)
        # Le fait n'a pas de citoyen propre : sa donnee personnelle
        # passe par le passeport (qui porte le citoyen).
        self.assertIn("passeport", FaitChronologique.DONNEES_PERSONNELLES)
        self.assertIn("piece", PiecePasseport.DONNEES_PERSONNELLES)

    def test_etapes_b1_vides_ne_fabriquent_aucune_categorie(self):
        etapes_b1 = [
            {
                "code_etape": "etape_sans_piece",
                "pieces": [],
                "libelles_i18n": {"fr": "Etape vide"},
            },
            {
                "code_etape": "etape_avec_piece",
                "pieces": ["Acte de naissance"],
                "libelles_i18n": {"fr": "Etape avec piece"},
            },
        ]
        controles = [
            {"cle": "p0", "origine": "piece", "texte": "Piece justificative principale"}
        ]
        categories = extraire_categories_attendues(
            type_situation="situation_mre_dossier",
            controles_f10=controles,
            etapes_catalogue_b1=etapes_b1,
            langue="fr",
        )
        self.assertEqual(len(categories), 1)
        self.assertEqual(categories[0]["code_categorie"], "f10:p0")

    def test_chronologie_tri_deterministe_et_journal(self):
        passeport = creer_passeport_preuves(
            citoyen=self.citoyen,
            titre="Suivi chronologique",
            type_situation="litige_civil_general",
            domaine=self.domaine,
        )
        f2 = enregistrer_fait_chronologique(
            passeport=passeport,
            acteur=self.user,
            date_fait=datetime.date(2026, 3, 15),
            intitule="Mise en demeure envoyee",
            domaine=self.domaine,
        )
        f1 = enregistrer_fait_chronologique(
            passeport=passeport,
            acteur=self.user,
            date_fait=datetime.date(2026, 1, 10),
            intitule="Signature du contrat",
            domaine=self.domaine,
        )
        rattacher_piece_au_fait(
            fait=f1,
            piece=self.piece_1,
            code_categorie="f10:p0",
            statut_documentaire=STATUT_PRESENTE,
        )
        rattacher_piece_au_fait(
            fait=f2,
            piece=self.piece_2,
            code_categorie="f10:p1",
            statut_documentaire=STATUT_A_VERIFIER_OU_A_COMPLETER,
        )

        chrono = obtenir_chronologie_ordonnee(passeport)
        self.assertEqual([item["fait_id"] for item in chrono], [f1.pk, f2.pk])
        self.assertEqual(chrono[0]["pieces"][0]["nom_fichier"], "contrat_bail.pdf")
        self.assertEqual(
            chrono[1]["pieces"][0]["statut_documentaire"],
            STATUT_A_VERIFIER_OU_A_COMPLETER,
        )
        self.assertTrue(
            JournalHorodate.objects.filter(acteur=self.user).count() >= 4
        )

    def test_cartographie_trois_statuts_fixes(self):
        passeport = creer_passeport_preuves(
            citoyen=self.citoyen,
            titre="Cartographie pieces",
            type_situation="litige_civil_general",
            domaine=self.domaine,
        )
        fait = enregistrer_fait_chronologique(
            passeport=passeport,
            acteur=self.user,
            date_fait=datetime.date(2026, 2, 1),
            intitule="Depot initial",
            domaine=self.domaine,
        )
        rattacher_piece_au_fait(
            fait=fait,
            piece=self.piece_1,
            code_categorie="f10:p0",
            statut_documentaire=STATUT_PRESENTE,
        )
        rattacher_piece_au_fait(
            fait=fait,
            piece=self.piece_2,
            code_categorie="f10:p1",
            statut_documentaire=STATUT_A_VERIFIER_OU_A_COMPLETER,
        )
        controles = [
            {"cle": "e0", "origine": "etape", "texte": "Etape prealable"},
            {"cle": "p0", "origine": "piece", "texte": "Contrat signe"},
            {"cle": "p1", "origine": "piece", "texte": "Justificatif de paiement"},
        ]
        carto = cartographier_pieces_passeport(
            passeport=passeport,
            controles_f10=controles,
            etapes_catalogue_b1=[],
        )
        statuts_obtenus = {c["code_categorie"]: c["statut"] for c in carto["categories"]}
        self.assertEqual(statuts_obtenus["f10:e0"], STATUT_MANQUANTE)
        self.assertEqual(statuts_obtenus["f10:p0"], STATUT_PRESENTE)
        self.assertEqual(
            statuts_obtenus["f10:p1"], STATUT_A_VERIFIER_OU_A_COMPLETER
        )
        for s in statuts_obtenus.values():
            self.assertIn(s, STATUTS_FIXES)

    def test_passerelle_dossier_f8_et_mots_interdits(self):
        passeport = creer_passeport_preuves(
            citoyen=self.citoyen,
            titre="Dossier vers F8",
            type_situation="litige_civil_general",
            domaine=self.domaine,
        )
        enregistrer_fait_chronologique(
            passeport=passeport,
            acteur=self.user,
            date_fait=datetime.date(2026, 4, 5),
            intitule="Constat etabli",
            domaine=self.domaine,
        )
        dossier = verser_vers_dossier_f8(passeport)
        self.assertIsInstance(dossier, DossierF8)
        self.assertEqual(dossier.citoyen, self.citoyen)
        self.assertIn("Constat etabli", dossier.faits_resumes)
        self.assertFalse(hasattr(dossier, "domaine"))

        with self.assertRaises(ValidationError):
            enregistrer_fait_chronologique(
                passeport=passeport,
                acteur=self.user,
                date_fait=datetime.date(2026, 4, 6),
                intitule="Resultat garanti et remboursé",
                domaine=self.domaine,
            )

        with self.assertRaises(ValidationError):
            enregistrer_fait_chronologique(
                passeport=passeport,
                acteur=self.user,
                date_fait=datetime.date(2026, 4, 7),
                intitule="Document valant preuve légale et horodatage certifié",
                domaine=self.domaine,
            )
