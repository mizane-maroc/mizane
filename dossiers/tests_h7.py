"""Tests du service H7 (bibliotheque privee de modeles et clauses du cabinet, palier 3)."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase, override_settings

from communs.constantes import (
    PALIER_2,
    PALIER_3,
    ROLE_AVOCAT,
    ROLE_CITOYEN,
    STATUT_PUBLIE,
)
from comptes.models import Avocat, Citoyen, Utilisateur
from corpus.models import Domaine, ModeleActe
from dossiers.models import Acte, DossierF8
from dossiers.services_h7 import (
    MENTION_RESPONSABILITE_AVOCAT_H7,
    enregistrer_variante_privee_h7,
    exporter_variante_privee_h7,
)


@override_settings(MIZANE_ACCES_OUVERT=False)
class BibliothequePriveeCabinetH7Tests(TestCase):
    def setUp(self):
        self.user_p3 = Utilisateur.objects.create_user(
            email="avocat.p3.h7@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        self.avocat_p3 = Avocat.objects.create(
            utilisateur=self.user_p3,
            nom_complet="Me Karim Benjelloun",
            ville="Casablanca",
            barreau="Casablanca",
            palier=PALIER_3,
        )

        self.user_p2 = Utilisateur.objects.create_user(
            email="avocat.p2.h7@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_AVOCAT,
        )
        self.avocat_p2 = Avocat.objects.create(
            utilisateur=self.user_p2,
            nom_complet="Me Salma Tazi",
            ville="Rabat",
            barreau="Rabat",
            palier=PALIER_2,
        )

        self.user_citoyen = Utilisateur.objects.create_user(
            email="citoyen.h7@mizane.ma",
            password="MotDePasseValide123!",
            role=ROLE_CITOYEN,
        )
        self.citoyen = Citoyen.objects.create(
            utilisateur=self.user_citoyen,
            nom_complet="Youssef Mansouri",
        )
        self.dossier = DossierF8.objects.create(
            citoyen=self.citoyen,
            avocat=self.avocat_p3,
            titre="Dossier cabinet palier 3",
            faits_resumes="Preparation d'acte avec clause privee.",
            consentement=True,
        )

        self.modele_bo = ModeleActe.objects.create(
            type_acte=ModeleActe.TYPE_MISE_EN_DEMEURE,
            texte_modele="Clause de base pour {{client_nom}}.",
            statut="actif",
        )

    def test_variante_privee_variables_dynamiques_et_mention_avant_export(self):
        creation = enregistrer_variante_privee_h7(
            avocat=self.avocat_p3,
            modele_bo=self.modele_bo,
            titre_variante="Clause garantie client MRE",
            contenu_clause=(
                "Partie : {{client_nom}}, dossier ref {{dossier_ref}}."
            ),
            dossier=self.dossier,
            format_fichier=Acte.FORMAT_PDF,
        )
        acte = creation["acte"]
        self.assertFalse(acte.mention_affichee)

        # Blocage sans acceptation de la mention obligatoire
        with self.assertRaises(ValidationError):
            exporter_variante_privee_h7(
                acte=acte,
                avocat=self.avocat_p3,
                variables_dynamiques={
                    "client_nom": "Youssef Mansouri",
                    "dossier_ref": "REF-2026-01",
                },
                mention_responsabilite_acceptee=False,
            )

        # Export autorise avec mention acceptee et variables injectees
        export = exporter_variante_privee_h7(
            acte=acte,
            avocat=self.avocat_p3,
            variables_dynamiques={
                "client_nom": "Youssef Mansouri",
                "dossier_ref": "REF-2026-01",
            },
            mention_responsabilite_acceptee=True,
        )
        self.assertTrue(export["pret_pour_export"])
        self.assertTrue(export["mention_affichee"])
        self.assertEqual(
            export["mention_obligatoire"], MENTION_RESPONSABILITE_AVOCAT_H7
        )
        self.assertIn("Youssef Mansouri", export["texte_rendu"])
        self.assertIn("REF-2026-01", export["texte_rendu"])

    def test_palier_2_refuse_acces_bibliotheque_privee(self):
        with self.assertRaises(PermissionDenied):
            enregistrer_variante_privee_h7(
                avocat=self.avocat_p2,
                modele_bo=self.modele_bo,
                titre_variante="Clause non autorisee",
                contenu_clause="Texte {{client_nom}}",
            )
