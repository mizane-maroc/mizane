"""Tests Lot 6 : Boite a Idees (criteres 4.14.1 et 4.14.2)."""
import shutil
import tempfile
import wave

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from communaute.models import Idee, Vote
from communaute.services_idees import (
    fusionner_idees,
    moderer_et_publier_idee,
    refuser_idee,
    soumettre_idee,
    voter_pour_idee,
)
from comptes.models import Citoyen
from corpus.models import Domaine
from journal.models import JournalHorodate, Notification

Utilisateur = get_user_model()
MOT_DE_PASSE = "MotDePasseSolide2026!"
MEDIA_TEST = tempfile.mkdtemp()
STOCKAGE_TEST = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": MEDIA_TEST},
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}


def creer_utilisateur(email, role="citoyen"):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password(MOT_DE_PASSE)
    utilisateur.save()
    if role == "citoyen":
        Citoyen.objects.create(
            utilisateur=utilisateur, nom_complet="Citoyen Test"
        )
    return utilisateur


def creer_domaine():
    return Domaine.objects.create(slug="famille", nom="Famille")


def fabriquer_wav(secondes):
    """Fichier WAV silencieux de N secondes (8000 Hz, 16 bits)."""
    chemin = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    with wave.open(chemin.name, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8000)
        wav.writeframes(b"\x00\x00" * 8000 * secondes)
    with open(chemin.name, "rb") as fichier:
        contenu = fichier.read()
    return SimpleUploadedFile("note.wav", contenu, content_type="audio/wav")


@override_settings(STORAGES=STOCKAGE_TEST)
class SoumettreIdeeTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_TEST, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")
        self.avocat = creer_utilisateur("avocat@example.ma", role="avocat")
        self.admin = creer_utilisateur("admin@example.ma", role="admin")
        self.domaine = creer_domaine()

    def test_soumission_privee_par_defaut(self):
        """Critere 4.14.1 : privee par defaut, jamais publiee
        automatiquement."""
        resultat = soumettre_idee(
            self.citoyen,
            Idee.CATEGORIE_OUTIL_CALCUL,
            self.domaine,
            "Calculateur pension",
        )
        self.assertEqual(resultat["statut"], "RECUE")
        self.assertFalse(resultat["est_publique"])
        idee = Idee.objects.get(pk=resultat["idee_id"])
        self.assertEqual(idee.statut, Idee.STATUT_PRIVEE)
        self.assertEqual(idee.mur, Idee.MUR_CITOYENS)
        self.assertEqual(idee.nombre_votes, 0)

    def test_soumission_avocat_sur_mur_avocats(self):
        """Correction B1 : le mur depend de notre role avocat,
        pas d'un role AVOCAT_* inexistant."""
        resultat = soumettre_idee(
            self.avocat,
            Idee.CATEGORIE_QUESTION_LOI,
            self.domaine,
            "Question de procedure",
        )
        idee = Idee.objects.get(pk=resultat["idee_id"])
        self.assertEqual(idee.mur, Idee.MUR_AVOCATS)

    def test_texte_trop_long_refuse(self):
        resultat = soumettre_idee(
            self.citoyen,
            Idee.CATEGORIE_OUTIL_CALCUL,
            self.domaine,
            "x" * 301,
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        self.assertEqual(Idee.objects.count(), 0)

    def test_texte_300_caracteres_accepte(self):
        resultat = soumettre_idee(
            self.citoyen,
            Idee.CATEGORIE_OUTIL_CALCUL,
            self.domaine,
            "x" * 300,
        )
        self.assertEqual(resultat["statut"], "RECUE")

    def test_vide_refuse(self):
        resultat = soumettre_idee(
            self.citoyen,
            Idee.CATEGORIE_OUTIL_CALCUL,
            self.domaine,
            "   ",
        )
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_audio_duree_reelle_mesuree(self):
        """Correction B7 : la duree reelle du fichier est mesuree
        (ffprobe), pas seulement le nombre declare."""
        fichier = fabriquer_wav(2)
        resultat = soumettre_idee(
            self.citoyen,
            Idee.CATEGORIE_OUTIL_CALCUL,
            self.domaine,
            "",
            fichier_audio=fichier,
            duree_audio_secondes=0,
        )
        self.assertEqual(resultat["statut"], "RECUE")
        idee = Idee.objects.get(pk=resultat["idee_id"])
        self.assertEqual(idee.duree_audio_secondes, 2)
        self.assertEqual(idee.texte_original, "")

    def test_audio_trop_long_refuse_meme_si_declare_court(self):
        """Correction B7 : un fichier de 31 s declare 10 s est
        refuse (la mesure reelle fait foi)."""
        fichier = fabriquer_wav(31)
        resultat = soumettre_idee(
            self.citoyen,
            Idee.CATEGORIE_OUTIL_CALCUL,
            self.domaine,
            "",
            fichier_audio=fichier,
            duree_audio_secondes=10,
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        self.assertEqual(Idee.objects.count(), 0)

    def test_audio_trop_lourd_refuse(self):
        contenu = b"x" * (1024 * 1024 + 1)
        fichier = SimpleUploadedFile(
            "gros.mp3", contenu, content_type="audio/mpeg"
        )
        resultat = soumettre_idee(
            self.citoyen,
            Idee.CATEGORIE_OUTIL_CALCUL,
            self.domaine,
            "",
            fichier_audio=fichier,
            duree_audio_secondes=10,
        )
        self.assertEqual(resultat["statut"], "ERREUR")
        self.assertEqual(Idee.objects.count(), 0)


@override_settings(STORAGES=STOCKAGE_TEST)
class ModerationIdeeTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_TEST, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")
        self.autre = creer_utilisateur("autre@example.ma")
        self.avocat = creer_utilisateur("avocat@example.ma", role="avocat")
        self.admin = creer_utilisateur("admin@example.ma", role="admin")
        self.domaine = creer_domaine()
        self.idee = Idee.objects.create(
            auteur=self.citoyen,
            texte_original="Calculateur pension",
            categorie=Idee.CATEGORIE_OUTIL_CALCUL,
            domaine=self.domaine,
        )

    def test_publication_reservee_admin(self):
        resultat = moderer_et_publier_idee(
            self.idee, self.citoyen, "Titre"
        )
        self.assertEqual(resultat["statut"], "REFUSE")
        self.idee.refresh_from_db()
        self.assertEqual(self.idee.statut, Idee.STATUT_PRIVEE)

    def test_publication_sans_titre_refusee(self):
        """Correction B14 : titre public vide refuse."""
        resultat = moderer_et_publier_idee(self.idee, self.admin, "   ")
        self.assertEqual(resultat["statut"], "ERREUR")
        self.idee.refresh_from_db()
        self.assertEqual(self.idee.statut, Idee.STATUT_PRIVEE)

    def test_publication_notifie_auteur_et_journalise(self):
        """Critere 4.14.2 : notification a l'auteur a la
        publication, journal validation_idee."""
        moderer_et_publier_idee(self.idee, self.admin, "Calculateur")
        self.assertTrue(
            Notification.objects.filter(
                utilisateur=self.citoyen,
                type_notification=Notification.TYPE_IDEE_PUBLIEE,
            ).exists()
        )
        self.assertTrue(
            JournalHorodate.objects.filter(
                evenement=JournalHorodate.EVENEMENT_VALIDATION_IDEE,
                idee=self.idee,
            ).exists()
        )

    def test_republication_notifie_les_votants(self):
        """Critere 4.14.2 : les votants sont notifies quand une
        idee portant leurs votes est publiee."""
        moderer_et_publier_idee(self.idee, self.admin, "Calculateur")
        voter_pour_idee(self.idee, self.autre)
        troisieme = creer_utilisateur("trois@example.ma")
        voter_pour_idee(self.idee, troisieme)
        Notification.objects.all().delete()
        moderer_et_publier_idee(self.idee, self.admin, "Calculateur v2")
        for votant in (self.autre, troisieme):
            self.assertTrue(
                Notification.objects.filter(
                    utilisateur=votant,
                    type_notification=Notification.TYPE_IDEE_PUBLIEE,
                ).exists()
            )

    def test_refus_avec_motif(self):
        resultat = refuser_idee(self.idee, self.admin, "Hors sujet")
        self.assertEqual(resultat["statut"], "REFUSEE")
        self.idee.refresh_from_db()
        self.assertEqual(self.idee.statut, Idee.STATUT_REFUSEE)
        self.assertEqual(self.idee.motif_refus, "Hors sujet")


@override_settings(STORAGES=STOCKAGE_TEST)
class VoteIdeeTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")
        self.autre = creer_utilisateur("autre@example.ma")
        self.avocat = creer_utilisateur("avocat@example.ma", role="avocat")
        self.admin = creer_utilisateur("admin@example.ma", role="admin")
        self.domaine = creer_domaine()
        self.idee = Idee.objects.create(
            auteur=self.citoyen,
            texte_original="Calculateur pension",
            categorie=Idee.CATEGORIE_OUTIL_CALCUL,
            domaine=self.domaine,
            statut=Idee.STATUT_PUBLIEE,
            titre_court="Calculateur",
        )

    def test_vote_avant_publication_refuse(self):
        privee = Idee.objects.create(
            auteur=self.citoyen,
            texte_original="Privee",
            categorie=Idee.CATEGORIE_OUTIL_CALCUL,
            domaine=self.domaine,
        )
        resultat = voter_pour_idee(privee, self.autre)
        self.assertEqual(resultat["statut"], "ERREUR")

    def test_vote_unique(self):
        premier = voter_pour_idee(self.idee, self.autre)
        self.assertEqual(premier["statut"], "VOTE_ENREGISTRE")
        self.assertEqual(premier["compteur_votes"], 1)
        deuxieme = voter_pour_idee(self.idee, self.autre)
        self.assertEqual(deuxieme["statut"], "DEJA_VOTE")
        self.assertEqual(deuxieme["compteur_votes"], 1)
        self.idee.refresh_from_db()
        self.assertEqual(self.idee.nombre_votes, 1)

    def test_citoyen_ne_vote_pas_sur_mur_avocats(self):
        """Correction B10 : le vote controle le mur."""
        idee_avocats = Idee.objects.create(
            auteur=self.avocat,
            texte_original="Idee avocats",
            categorie=Idee.CATEGORIE_QUESTION_LOI,
            domaine=self.domaine,
            mur=Idee.MUR_AVOCATS,
            statut=Idee.STATUT_PUBLIEE,
            titre_court="Idee avocats",
        )
        resultat = voter_pour_idee(idee_avocats, self.citoyen)
        self.assertEqual(resultat["statut"], "REFUSE")
        self.assertEqual(Vote.objects.filter(idee=idee_avocats).count(), 0)

    def test_avocat_ne_vote_pas_sur_mur_citoyens(self):
        resultat = voter_pour_idee(self.idee, self.avocat)
        self.assertEqual(resultat["statut"], "REFUSE")


@override_settings(STORAGES=STOCKAGE_TEST)
class FusionIdeeTests(TestCase):
    def setUp(self):
        self.citoyen = creer_utilisateur("citoyen@example.ma")
        self.autre = creer_utilisateur("autre@example.ma")
        self.troisieme = creer_utilisateur("trois@example.ma")
        self.admin = creer_utilisateur("admin@example.ma", role="admin")
        self.domaine = creer_domaine()

    def _publier(self, auteur, texte, titre):
        idee = Idee.objects.create(
            auteur=auteur,
            texte_original=texte,
            categorie=Idee.CATEGORIE_OUTIL_CALCUL,
            domaine=self.domaine,
        )
        moderer_et_publier_idee(idee, self.admin, titre)
        return idee

    def test_fusion_additionne_sans_double_comptage(self):
        """Critere 4.14.2 : fusion avec addition des compteurs."""
        principale = self._publier(
            self.citoyen, "Calculateur pension", "Calculateur"
        )
        doublon = self._publier(
            self.autre, "Simulateur nafaqa", "Simulateur"
        )
        voter_pour_idee(principale, self.autre)
        voter_pour_idee(doublon, self.citoyen)
        voter_pour_idee(doublon, self.troisieme)
        resultat = fusionner_idees(principale, doublon, self.admin)
        self.assertEqual(resultat["statut"], "FUSIONNEE")
        self.assertEqual(resultat["total_votes"], 3)
        principale.refresh_from_db()
        self.assertEqual(principale.nombre_votes, 3)
        doublon.refresh_from_db()
        self.assertEqual(doublon.statut, Idee.STATUT_REFUSEE)
        self.assertIn("Fusionnee", doublon.motif_refus)

    def test_fusion_avec_soi_meme_refusee(self):
        """Correction B9."""
        idee = self._publier(self.citoyen, "Idee", "Idee")
        resultat = fusionner_idees(idee, idee, self.admin)
        self.assertEqual(resultat["statut"], "ERREUR")
        idee.refresh_from_db()
        self.assertEqual(idee.statut, Idee.STATUT_PUBLIEE)
