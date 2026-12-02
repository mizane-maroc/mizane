"""Tests P1.7 : diff de veille, archivage, notifications et
commande watch_bo.

Gardes verifiees : aucune publication sans validation humaine et
sans avis ecrit de l'avocat (0 archive et 0 notification dans les
deux cas de blocage), notifications uniquement apres publication.
"""
from datetime import date, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import TestCase

from corpus.models import (
    AbonnementDomaineVeille,
    ArchiveArticleBO,
    ArticleBO,
    Domaine,
    NotificationVeilleBO,
)
from corpus.services_veille import (
    calculer_diff_articles,
    cle_tri_naturel_article,
    detecter_articles_a_reverifier,
    publier_article_bo_avec_archivage,
)

Utilisateur = get_user_model()


def creer_utilisateur(email, langue="fr"):
    utilisateur = Utilisateur(
        email=email, role="citoyen", langue_preferee=langue
    )
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


class TriNaturelTests(TestCase):
    def test_tri_naturel_1_2_10(self):
        numeros = ["10", "2", "1", "30", "3"]
        tries = sorted(numeros, key=cle_tri_naturel_article)
        self.assertEqual(tries, ["1", "2", "3", "10", "30"])

    def test_tri_naturel_avec_suffixe(self):
        numeros = ["10 bis", "2", "10"]
        tries = sorted(numeros, key=cle_tri_naturel_article)
        self.assertEqual(tries, ["2", "10", "10 bis"])


class CalculerDiffTests(TestCase):
    def test_diff_ajoutes_modifies_abroges_ordre_naturel(self):
        avant = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "2",
                "texte": "ancien 2",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "5",
                "texte": "ancien 5",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "10",
                "texte": "ancien 10",
            },
        ]
        apres = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "10",
                "texte": "nouveau 10",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "1",
                "texte": "nouveau 1",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "2",
                "texte": "nouveau 2",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "3",
                "texte": "nouveau 3",
            },
        ]
        diff = calculer_diff_articles(avant, apres)
        self.assertEqual(
            [a["article_numero"] for a in diff["ajoutes"]],
            ["1", "3"],
        )
        self.assertEqual(
            [a["article_numero"] for a in diff["modifies"]],
            ["2", "10"],
        )
        self.assertEqual(
            [a["article_numero"] for a in diff["abroges"]],
            ["5"],
        )
        self.assertEqual(diff["modifies"][0]["texte"], "nouveau 2")

    def test_diff_vide(self):
        articles = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "1",
                "texte": "meme texte",
            }
        ]
        diff = calculer_diff_articles(articles, list(articles))
        self.assertEqual(
            diff, {"ajoutes": [], "modifies": [], "abroges": []}
        )

    def test_diff_deterministe(self):
        avant = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "2",
                "texte": "ancien",
            }
        ]
        apres = [
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "10",
                "texte": "nouveau 10",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "1",
                "texte": "nouveau 1",
            },
            {
                "loi_numero": "Loi 58-25",
                "article_numero": "2",
                "texte": "nouveau 2",
            },
        ]
        premier = calculer_diff_articles(avant, apres)
        second = calculer_diff_articles(list(reversed(avant)), list(apres))
        self.assertEqual(premier, second)


class DetecterAReverifierTests(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        aujourd_hui = date.today()
        self.vieux = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="النص القديم",
            date_verification=aujourd_hui - timedelta(days=200),
        )
        self.recent = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="31",
            texte_arabe="النص الحديث",
            date_verification=aujourd_hui - timedelta(days=10),
        )
        self.limite = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="32",
            texte_arabe="النص limite",
            date_verification=aujourd_hui - timedelta(days=180),
        )
        self.jamais_verifie = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="33",
            texte_arabe="النص jamais verifie",
            date_verification=None,
        )

    def test_seuil_180_jours_par_defaut(self):
        trouves = detecter_articles_a_reverifier(
            ArticleBO.objects.all()
        )
        self.assertIn(self.vieux, list(trouves))
        self.assertNotIn(self.recent, list(trouves))
        self.assertNotIn(self.limite, list(trouves))
        self.assertIn(self.jamais_verifie, list(trouves))

    def test_seuil_personnalise(self):
        trouves = detecter_articles_a_reverifier(
            ArticleBO.objects.all(), jours=10
        )
        self.assertIn(self.vieux, list(trouves))
        self.assertIn(self.limite, list(trouves))
        self.assertNotIn(self.recent, list(trouves))


class BlocagePublicationTests(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="النص القديم",
            traduction_francaise="Ancienne traduction.",
            date_verification=date(2026, 8, 23),
        )
        utilisateur = creer_utilisateur("abonne@test.ma", "fr")
        AbonnementDomaineVeille.objects.create(
            utilisateur=utilisateur, domaine=self.domaine, actif=True
        )

    def test_blocage_sans_validation_humaine(self):
        with self.assertRaises(PermissionDenied):
            publier_article_bo_avec_archivage(
                self.article,
                "النص الجديد",
                "Nouvelle traduction.",
                validation_humaine=False,
                avis_ecrit_avocat=True,
            )
        self.assertEqual(ArchiveArticleBO.objects.count(), 0)
        self.assertEqual(NotificationVeilleBO.objects.count(), 0)
        self.article.refresh_from_db()
        self.assertEqual(self.article.texte_arabe, "النص القديم")

    def test_blocage_sans_avis_avocat(self):
        with self.assertRaises(PermissionDenied):
            publier_article_bo_avec_archivage(
                self.article,
                "النص الجديد",
                "Nouvelle traduction.",
                validation_humaine=True,
                avis_ecrit_avocat=False,
            )
        self.assertEqual(ArchiveArticleBO.objects.count(), 0)
        self.assertEqual(NotificationVeilleBO.objects.count(), 0)
        self.article.refresh_from_db()
        self.assertEqual(self.article.texte_arabe, "النص القديم")


class PublicationArchivageNotificationsTests(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        self.autre_domaine = Domaine.objects.create(
            slug="travail", nom="Droit du travail"
        )
        self.article = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="النص القديم",
            traduction_francaise="Ancienne traduction.",
            bo_numero="BO 7485",
            bo_date=date(2026, 8, 23),
            date_verification=date(2026, 8, 23),
        )
        self.abonnes = {}
        for langue in ("fr", "ar", "dar", "en"):
            utilisateur = creer_utilisateur(
                f"abonne-{langue}@test.ma", langue
            )
            AbonnementDomaineVeille.objects.create(
                utilisateur=utilisateur, domaine=self.domaine, actif=True
            )
            self.abonnes[langue] = utilisateur
        inactif = creer_utilisateur("inactif@test.ma", "fr")
        AbonnementDomaineVeille.objects.create(
            utilisateur=inactif, domaine=self.domaine, actif=False
        )
        autre = creer_utilisateur("autre@test.ma", "fr")
        AbonnementDomaineVeille.objects.create(
            utilisateur=autre, domaine=self.autre_domaine, actif=True
        )

    def test_publication_archive_et_notifie_4_langues(self):
        resultat = publier_article_bo_avec_archivage(
            self.article,
            "النص الجديد",
            "Nouvelle traduction.",
            validation_humaine=True,
            avis_ecrit_avocat=True,
        )
        self.assertEqual(resultat["version_numero"], 1)
        self.assertEqual(resultat["notifications"], 4)

        self.article.refresh_from_db()
        self.assertEqual(self.article.texte_arabe, "النص الجديد")
        self.assertEqual(
            self.article.traduction_francaise, "Nouvelle traduction."
        )
        self.assertEqual(self.article.statut, "en_vigueur")
        self.assertEqual(
            self.article.date_verification, date.today()
        )

        self.assertEqual(ArchiveArticleBO.objects.count(), 1)
        archive = ArchiveArticleBO.objects.get()
        self.assertEqual(archive.version_numero, 1)
        self.assertEqual(archive.texte_arabe_archive, "النص القديم")
        self.assertEqual(
            archive.traduction_francaise_archive,
            "Ancienne traduction.",
        )
        self.assertEqual(archive.bo_numero, "BO 7485")
        self.assertIsNotNone(archive.publie_le)

        notifications = NotificationVeilleBO.objects.all()
        self.assertEqual(notifications.count(), 4)
        langues = {n.langue for n in notifications}
        self.assertEqual(langues, {"fr", "ar", "dar", "en"})
        for notification in notifications:
            self.assertEqual(notification.domaine, self.domaine)
            self.assertIn("30", notification.titre + notification.corps)
            self.assertIn("58-25", notification.corps)
        destinataires = {
            n.utilisateur.email for n in notifications
        }
        self.assertEqual(
            destinataires,
            {u.email for u in self.abonnes.values()},
        )

    def test_deuxieme_publication_version_2(self):
        publier_article_bo_avec_archivage(
            self.article,
            "النص الجديد",
            "Nouvelle traduction.",
            validation_humaine=True,
            avis_ecrit_avocat=True,
        )
        resultat = publier_article_bo_avec_archivage(
            self.article,
            "النص encore nouveau",
            "Traduction encore nouvelle.",
            validation_humaine=True,
            avis_ecrit_avocat=True,
        )
        self.assertEqual(resultat["version_numero"], 2)
        archives = list(
            ArchiveArticleBO.objects.order_by("version_numero")
        )
        self.assertEqual(len(archives), 2)
        self.assertEqual(archives[1].texte_arabe_archive, "النص الجديد")
        self.assertEqual(NotificationVeilleBO.objects.count(), 8)


class WatchBoCommandTests(TestCase):
    def setUp(self):
        self.domaine = Domaine.objects.create(
            slug="procedure-civile", nom="Procedure civile"
        )
        aujourd_hui = date.today()
        self.vieux = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="30",
            texte_arabe="النص القديم",
            date_verification=aujourd_hui - timedelta(days=200),
        )
        self.recent = ArticleBO.objects.create(
            domaine=self.domaine,
            loi_numero="Loi 58-25",
            article_numero="31",
            texte_arabe="النص الحديث",
            date_verification=aujourd_hui - timedelta(days=10),
        )

    def test_watch_bo_liste_seuil_defaut(self):
        sortie = StringIO()
        call_command("watch_bo", stdout=sortie)
        texte = sortie.getvalue()
        self.assertIn("1 texte(s) a re-verifier", texte)
        self.assertIn("Loi 58-25, article 30", texte)
        self.assertNotIn("article 31", texte)

    def test_watch_bo_option_jours(self):
        sortie = StringIO()
        call_command("watch_bo", jours=5, stdout=sortie)
        texte = sortie.getvalue()
        self.assertIn("2 texte(s) a re-verifier", texte)
        self.assertIn("Loi 58-25, article 30", texte)
        self.assertIn("Loi 58-25, article 31", texte)

    def test_watch_bo_aucun_texte(self):
        self.vieux.date_verification = date.today()
        self.vieux.save()
        self.recent.date_verification = date.today()
        self.recent.save()
        sortie = StringIO()
        call_command("watch_bo", stdout=sortie)
        self.assertIn("0 texte(s) a re-verifier", sortie.getvalue())
