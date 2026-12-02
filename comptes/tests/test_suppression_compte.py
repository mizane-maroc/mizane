"""Tests de la suppression et anonymisation de compte (loi 09-08,
Lot 7, reecrite pour nos modeles).

La suppression supprime ou anonymise toutes les donnees
personnelles, conserve les journaux legaux (F8 art. 143 et
paiements) et les traces comptables anonymisees, revoque les
sessions et les jetons, et anonymise le compte.
"""
import json
import shutil
import tempfile
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from communaute.models import Idee, NoteBourse, Vote
from comptes.models import (
    Avocat,
    Citoyen,
    ConventionPilote,
    JetonAPI,
    SessionUtilisateur,
)
from comptes.services_suppression import supprimer_compte
from comptes.views_suppression import api_supprimer_compte
from corpus.models import Domaine, ModeleActe, QuestionVerifiee
from dossiers.models import (
    Acte,
    AlerteDelai,
    Calcul,
    Coffre,
    DossierF8,
    Passeport,
    Piece,
)
from journal.models import JournalHorodate, Notification
from paiements.models import Abonnement, BonPrepaye, Paiement
from parcours.models import Favori, Parcours, VerificationF10

Utilisateur = get_user_model()


def creer_utilisateur(email, role="citoyen", telephone=None):
    utilisateur = Utilisateur(
        email=email, role=role, telephone=telephone
    )
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def creer_citoyen(email="citoyen@example.com"):
    utilisateur = creer_utilisateur(email, "citoyen")
    return Citoyen.objects.create(
        utilisateur=utilisateur,
        nom_complet="Citoyen Test",
        telephone="0611111111",
        ville="Casablanca",
    )


def creer_avocat(email="avocat@example.com", palier=2):
    utilisateur = creer_utilisateur(email, "avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
    )


def creer_question():
    domaine = Domaine.objects.create(slug="travail", nom="Travail")
    return QuestionVerifiee.objects.create(
        domaine=domaine, numero=1, intitule="Question test"
    )


class SuppressionCompteTestCase(TestCase):
    """Base : les fichiers partent dans un dossier temporaire."""

    def setUp(self):
        self.dossier_media = tempfile.mkdtemp()
        self._surcharge_media = override_settings(
            MEDIA_ROOT=self.dossier_media
        )
        self._surcharge_media.enable()

    def tearDown(self):
        self._surcharge_media.disable()
        shutil.rmtree(self.dossier_media, ignore_errors=True)


class TestsSuppressionCitoyen(SuppressionCompteTestCase):
    def test_suppression_citoyen_complete(self):
        citoyen = creer_citoyen()
        utilisateur = citoyen.utilisateur
        question = creer_question()
        dossier = DossierF8.objects.create(
            citoyen=citoyen,
            titre="Dossier test",
            faits_resumes="Faits resumes personnels.",
            consentement=True,
            consentement_date=timezone.now(),
        )
        piece_dossier = Piece.objects.create(
            dossier=dossier,
            fichier=SimpleUploadedFile("piece.pdf", b"contenu"),
            nom_fichier="piece.pdf",
        )
        coffre = Coffre.objects.create(citoyen=citoyen, nom="Coffre")
        piece_coffre = Piece.objects.create(
            coffre=coffre,
            fichier=SimpleUploadedFile("preuve.pdf", b"preuve"),
            nom_fichier="preuve.pdf",
        )
        Passeport.objects.create(
            citoyen=citoyen,
            membres_famille=[{"nom": "Epoux"}],
            dossier_prepare="Dossier prepare.",
            personne_confiance_nom="Ami",
            personne_confiance_contact="0600000000",
        )
        Idee.objects.create(
            auteur=utilisateur,
            texte_original="Idee de test.",
            note_vocale=SimpleUploadedFile("note.mp3", b"audio"),
        )
        autre = creer_utilisateur("autre@example.com")
        autre_idee = Idee.objects.create(
            auteur=autre, texte_original="Idee d'un autre."
        )
        Vote.objects.create(idee=autre_idee, votant=utilisateur)
        idee_utilisateur = Idee.objects.get(auteur=utilisateur)
        Vote.objects.create(idee=idee_utilisateur, votant=autre)
        Parcours.objects.create(
            utilisateur=utilisateur, question=question
        )
        Favori.objects.create(utilisateur=utilisateur, question=question)
        VerificationF10.objects.create(
            utilisateur=utilisateur,
            question=question,
            reponses={"e0": "controle"},
        )
        Calcul.objects.create(
            utilisateur=utilisateur,
            type_calcul="delai",
            entrees={"a": 1},
            resultat={"b": 2},
        )
        Notification.objects.create(
            utilisateur=utilisateur,
            type_notification="delai",
            contenu="Rappel personnel.",
        )
        abonnement = Abonnement.objects.create(
            utilisateur=utilisateur,
            type_abonnement="citoyen_mensuel",
            montant=Decimal("149"),
        )
        paiement = Paiement.objects.create(
            utilisateur=utilisateur,
            abonnement=abonnement,
            montant=Decimal("149"),
            moyen="especes",
            code_reference_agent="MZN-TEST123",
            statut="confirme",
            confirme_le=timezone.now(),
        )
        BonPrepaye.objects.create(
            code_secret="BON-TEST-001",
            formule_cible="citoyen_mensuel",
            est_utilise=True,
            utilise_par=utilisateur,
            date_utilisation=timezone.now(),
        )
        jeton, _cle = JetonAPI.emettre(utilisateur, "test")
        magasin = SessionStore()
        magasin["_auth_user_id"] = str(utilisateur.pk)
        magasin.create()
        cle_session = magasin.session_key
        SessionUtilisateur.objects.create(
            utilisateur=utilisateur,
            cle_session=cle_session,
            date_expiration=timezone.now() + timedelta(days=1),
            active=True,
        )
        JournalHorodate.objects.create(
            evenement="transmission_f8",
            acteur=utilisateur,
            dossier=dossier,
            details={"consentement": True},
        )
        JournalHorodate.objects.create(
            evenement="paiement",
            acteur=utilisateur,
            paiement=paiement,
            details={"montant": "149"},
        )
        chemin_piece = piece_dossier.fichier.name
        chemin_preuve = piece_coffre.fichier.name
        chemin_note = idee_utilisateur.note_vocale.name
        self.assertTrue(default_storage.exists(chemin_piece))

        resultat = supprimer_compte(utilisateur)

        self.assertEqual(resultat["statut"], "SUPPRIME")
        utilisateur.refresh_from_db()
        self.assertFalse(utilisateur.is_active)
        self.assertEqual(
            utilisateur.email,
            f"compte_supprime_{utilisateur.pk}@anonymise.mizane.ma",
        )
        self.assertIsNone(utilisateur.telephone)
        self.assertEqual(utilisateur.first_name, "")
        self.assertFalse(utilisateur.has_usable_password())
        self.assertEqual(utilisateur.secret_totp_chiffre, "")
        self.assertFalse(
            Citoyen.objects.filter(pk=citoyen.pk).exists()
        )
        self.assertEqual(DossierF8.objects.count(), 0)
        self.assertEqual(Piece.objects.count(), 0)
        self.assertFalse(default_storage.exists(chemin_piece))
        self.assertFalse(default_storage.exists(chemin_preuve))
        self.assertFalse(default_storage.exists(chemin_note))
        self.assertEqual(Coffre.objects.count(), 0)
        self.assertEqual(Passeport.objects.count(), 0)
        self.assertEqual(Idee.objects.count(), 1)
        self.assertEqual(Vote.objects.count(), 0)
        autre_idee.refresh_from_db()
        self.assertEqual(autre_idee.nombre_votes, 0)
        self.assertEqual(Parcours.objects.count(), 0)
        self.assertEqual(Favori.objects.count(), 0)
        self.assertEqual(VerificationF10.objects.count(), 0)
        self.assertEqual(Calcul.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)
        abonnement.refresh_from_db()
        self.assertEqual(abonnement.statut, "annule")
        paiement.refresh_from_db()
        self.assertIsNone(paiement.code_reference_agent)
        self.assertIsNone(paiement.date_expiration_code)
        bon = BonPrepaye.objects.get(code_secret="BON-TEST-001")
        self.assertIsNone(bon.utilise_par)
        jeton.refresh_from_db()
        self.assertTrue(jeton.revoque)
        session_suivie = SessionUtilisateur.objects.get(
            cle_session=cle_session
        )
        self.assertFalse(session_suivie.active)
        self.assertFalse(
            Session.objects.filter(session_key=cle_session).exists()
        )
        lignes = JournalHorodate.objects.all()
        self.assertTrue(
            lignes.filter(evenement="transmission_f8").exists()
        )
        self.assertTrue(lignes.filter(evenement="paiement").exists())
        ligne_transmission = lignes.get(evenement="transmission_f8")
        self.assertIsNone(ligne_transmission.dossier)
        ligne_suppression = lignes.get(
            evenement="suppression_compte"
        )
        self.assertTrue(
            ligne_suppression.details["journaux_legaux_conserves"]
        )

    def test_deuxieme_suppression_refusee(self):
        citoyen = creer_citoyen()
        supprimer_compte(citoyen.utilisateur)
        with self.assertRaises(ValueError):
            supprimer_compte(citoyen.utilisateur)


class TestsSuppressionAvocat(SuppressionCompteTestCase):
    def test_suppression_avocat_detache_les_dossiers(self):
        avocat = creer_avocat()
        utilisateur = avocat.utilisateur
        avocat.en_tete_cabinet.save(
            "entete.pdf",
            SimpleUploadedFile("entete.pdf", b"entete"),
        )
        chemin_entete = avocat.en_tete_cabinet.name
        citoyen = creer_citoyen("citoyen2@example.com")
        dossier = DossierF8.objects.create(
            citoyen=citoyen,
            avocat=avocat,
            titre="Dossier recu",
            faits_resumes="Faits.",
            consentement=True,
            consentement_date=timezone.now(),
        )
        NoteBourse.objects.create(
            avocat=avocat, titre="Note", contenu="Contenu."
        )
        AlerteDelai.objects.create(
            avocat=avocat,
            libelle="Delai test",
            date_limite=timezone.now() + timedelta(days=10),
        )
        modele = ModeleActe.objects.create(
            type_acte="mise_en_demeure", texte_modele="Modele."
        )
        Acte.objects.create(
            avocat=avocat,
            modele=modele,
            donnees_injectees={"client": "Nom du client"},
        )
        ConventionPilote.objects.create(
            avocat=avocat, date_signature=date.today()
        )

        supprimer_compte(utilisateur)

        self.assertFalse(
            Avocat.objects.filter(pk=avocat.pk).exists()
        )
        self.assertEqual(NoteBourse.objects.count(), 0)
        self.assertEqual(AlerteDelai.objects.count(), 0)
        self.assertEqual(Acte.objects.count(), 0)
        self.assertEqual(ConventionPilote.objects.count(), 0)
        self.assertFalse(default_storage.exists(chemin_entete))
        dossier.refresh_from_db()
        self.assertIsNone(dossier.avocat)
        self.assertTrue(
            Citoyen.objects.filter(pk=citoyen.pk).exists()
        )
        utilisateur.refresh_from_db()
        self.assertFalse(utilisateur.is_active)


class TestsVueSuppressionCompte(TestCase):
    def setUp(self):
        self.usine = RequestFactory()
        self.utilisateur = creer_utilisateur("vue@example.com")
        _jeton, self.cle = JetonAPI.emettre(
            self.utilisateur, "test"
        )
        self.admin = creer_utilisateur("admin@example.com", "admin")
        _jeton_admin, self.cle_admin = JetonAPI.emettre(
            self.admin, "admin"
        )

    def _appel(self, cle, donnees):
        requete = self.usine.post(
            "/comptes/supprimer-compte/",
            data=json.dumps(donnees),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Token {cle}",
        )
        return api_supprimer_compte(requete)

    def test_sans_jeton_401(self):
        requete = self.usine.post(
            "/comptes/supprimer-compte/",
            data=json.dumps({"confirmation": True}),
            content_type="application/json",
        )
        reponse = api_supprimer_compte(requete)
        self.assertEqual(reponse.status_code, 401)

    def test_sans_confirmation_400(self):
        reponse = self._appel(self.cle, {})
        self.assertEqual(reponse.status_code, 400)
        self.utilisateur.refresh_from_db()
        self.assertTrue(self.utilisateur.is_active)

    def test_propre_compte_200(self):
        reponse = self._appel(self.cle, {"confirmation": True})
        self.assertEqual(reponse.status_code, 200)
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["statut"], "SUPPRIME")
        self.utilisateur.refresh_from_db()
        self.assertFalse(self.utilisateur.is_active)

    def test_autre_compte_non_admin_403(self):
        autre = creer_utilisateur("autre2@example.com")
        reponse = self._appel(
            self.cle,
            {"confirmation": True, "utilisateur_id": autre.pk},
        )
        self.assertEqual(reponse.status_code, 403)
        autre.refresh_from_db()
        self.assertTrue(autre.is_active)

    def test_admin_supprime_autre_compte_200(self):
        reponse = self._appel(
            self.cle_admin,
            {
                "confirmation": True,
                "utilisateur_id": self.utilisateur.pk,
            },
        )
        self.assertEqual(reponse.status_code, 200)
        self.utilisateur.refresh_from_db()
        self.assertFalse(self.utilisateur.is_active)

    def test_compte_introuvable_404(self):
        reponse = self._appel(
            self.cle_admin,
            {"confirmation": True, "utilisateur_id": 999999},
        )
        self.assertEqual(reponse.status_code, 404)

    def test_corps_json_invalide_400(self):
        requete = self.usine.post(
            "/comptes/supprimer-compte/",
            data="{json invalide",
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Token {self.cle}",
        )
        reponse = api_supprimer_compte(requete)
        self.assertEqual(reponse.status_code, 400)
