"""Tests du bordereau et du bundle PDF (lot 3, section 4.8).

Criteres 4.8.1 a 4.8.8 : en-tete complet, aucune piece inventee,
numerotation stable sans trou et determinisme, ordre fixe F3 puis
coffre, dossier vide, piece sans nom, bundle avec filigrane et
numeros de page exacts, aucune mention Mahakim ou e-Justice.
Exclusions et vues API en plus.
"""
import io
from datetime import datetime, timedelta, timezone

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import TestCase
from django.utils import timezone as tz_django
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from communs.constantes import DOSSIER_ACCEPTE, DOSSIER_NOUVEAU
from comptes.models import Avocat, Citoyen, JetonAPI, Specialite
from dossiers.models import DossierF8, Piece
from dossiers.pdf_bundle import (
    generer_bundle_pdf,
    obtenir_liste_pieces_ordonnee,
)
from journal.models import JournalHorodate

Utilisateur = get_user_model()


def _pdf_simple(textes):
    """PDF avec une page par texte."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for index, texte in enumerate(textes):
        if index:
            c.showPage()
        c.drawString(100, 750, texte)
    c.save()
    return buf.getvalue()


def _pdf_chiffre():
    """PDF protege par mot de passe."""
    writer = PdfWriter()
    writer.add_blank_page(612, 792)
    writer.encrypt("motdepasse")
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _jpg_simple():
    """Image JPEG valide (carre rouge)."""
    img = Image.new("RGB", (200, 200), color="red")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _textes_pages(pdf_bytes):
    """Texte de chaque page, espaces normalises."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return [
        " ".join((page.extract_text() or "").split())
        for page in reader.pages
    ]


def _creer_utilisateur(email, role):
    utilisateur = Utilisateur(email=email, role=role)
    utilisateur.set_password("motdepasse123")
    utilisateur.save()
    return utilisateur


def _creer_citoyen(email="citoyen@example.com"):
    utilisateur = _creer_utilisateur(email, "citoyen")
    return Citoyen.objects.create(
        utilisateur=utilisateur, nom_complet="Citoyen Test"
    )


def _creer_avocat(email="avocat@example.com", palier=2):
    utilisateur = _creer_utilisateur(email, "avocat")
    return Avocat.objects.create(
        utilisateur=utilisateur,
        nom_complet="Avocat Test",
        ville="Casablanca",
        barreau="Casablanca",
        palier=palier,
    )


def _creer_dossier(citoyen, avocat, statut=DOSSIER_ACCEPTE):
    specialite, _ = Specialite.objects.get_or_create(nom="travail")
    return DossierF8.objects.create(
        citoyen=citoyen,
        avocat=avocat,
        titre="Dossier licenciement test",
        specialite=specialite,
        ville="Casablanca",
        faits_resumes="Faits resumes du dossier.",
        statut=statut,
        consentement=True,
    )


def _creer_piece(
    dossier,
    nom_fichier,
    source,
    contenu,
    nom_stockage,
    numero_bordereau=None,
    date_depot=None,
):
    piece = Piece.objects.create(
        dossier=dossier,
        fichier=ContentFile(contenu, name=nom_stockage),
        nom_fichier=nom_fichier,
        source=source,
        numero_bordereau=numero_bordereau,
    )
    if date_depot is not None:
        # auto_now_add est contourne par update, pour fixer la date.
        Piece.objects.filter(pk=piece.pk).update(date_depot=date_depot)
        piece.refresh_from_db()
    return piece


def _date(annee, mois, jour):
    return datetime(annee, mois, jour, tzinfo=timezone.utc)


class BordereauTestCase(TestCase):
    """Generateur : ordre, numerotation, determinisme, cas limites."""

    def setUp(self):
        self.citoyen = _creer_citoyen()
        self.avocat = _creer_avocat()
        self.dossier = _creer_dossier(self.citoyen, self.avocat)

    def test_ordre_f3_d_abord_puis_coffre_par_date(self):
        # Critere 4.8.4 : F3 d'abord dans l'ordre de la check-list
        # (numero_bordereau), puis coffre et dossier par date.
        _creer_piece(
            self.dossier, "f3_deuxieme.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["F3 deuxieme"]), "f3_deuxieme.pdf",
            numero_bordereau=2, date_depot=_date(2026, 11, 10),
        )
        _creer_piece(
            self.dossier, "f3_premier.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["F3 premier"]), "f3_premier.pdf",
            numero_bordereau=1, date_depot=_date(2026, 11, 1),
        )
        _creer_piece(
            self.dossier, "f3_sans_numero.pdf",
            Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["F3 sans numero"]), "f3_sans_numero.pdf",
            date_depot=_date(2026, 10, 1),
        )
        _creer_piece(
            self.dossier, "coffre_ancien.pdf", Piece.SOURCE_COFFRE,
            _pdf_simple(["Coffre ancien"]), "coffre_ancien.pdf",
            date_depot=_date(2026, 9, 1),
        )
        _creer_piece(
            self.dossier, "coffre_recent.pdf", Piece.SOURCE_COFFRE,
            _pdf_simple(["Coffre recent"]), "coffre_recent.pdf",
            date_depot=_date(2026, 12, 1),
        )
        _creer_piece(
            self.dossier, "dossier_tres_ancien.pdf",
            Piece.SOURCE_DOSSIER_F8,
            _pdf_simple(["Dossier tres ancien"]),
            "dossier_tres_ancien.pdf",
            date_depot=_date(2026, 8, 1),
        )

        liste = obtenir_liste_pieces_ordonnee(self.dossier)
        self.assertEqual(
            [item["nom"] for item in liste],
            [
                "f3_premier.pdf",
                "f3_deuxieme.pdf",
                "f3_sans_numero.pdf",
                "dossier_tres_ancien.pdf",
                "coffre_ancien.pdf",
                "coffre_recent.pdf",
            ],
        )
        self.assertEqual(
            [item["numero"] for item in liste], [1, 2, 3, 4, 5, 6]
        )

    def test_numerotation_continue_et_determinisme(self):
        # Criteres 4.8.2 et 4.8.3 : aucune piece inventee, deux
        # generations identiques, numeros 1 a N sans trou.
        _creer_piece(
            self.dossier, "contrat.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["Contrat"]), "contrat.pdf",
            numero_bordereau=1, date_depot=_date(2026, 11, 1),
        )
        _creer_piece(
            self.dossier, "bulletin.pdf", Piece.SOURCE_COFFRE,
            _pdf_simple(["Bulletin"]), "bulletin.pdf",
            date_depot=_date(2026, 10, 1),
        )
        _creer_piece(
            self.dossier, "photo.jpg", Piece.SOURCE_COFFRE,
            _jpg_simple(), "photo.jpg",
            date_depot=_date(2026, 11, 5),
        )

        pdf_1, bordereau_1 = generer_bundle_pdf(self.dossier)
        pdf_2, bordereau_2 = generer_bundle_pdf(self.dossier)
        self.assertEqual(bordereau_1, bordereau_2)
        self.assertEqual(
            _textes_pages(pdf_1), _textes_pages(pdf_2)
        )
        self.assertEqual(
            [item["numero"] for item in bordereau_1], [1, 2, 3]
        )
        self.assertEqual(
            [item["nom"] for item in bordereau_1],
            ["contrat.pdf", "bulletin.pdf", "photo.jpg"],
        )
        self.assertEqual(
            [item["statut_bundle"] for item in bordereau_1],
            ["incluse", "incluse", "incluse"],
        )

    def test_dossier_vide(self):
        # Critere 4.8.5 : mention, total 0, pas d'erreur.
        pdf_bytes, bordereau = generer_bundle_pdf(self.dossier)
        self.assertEqual(bordereau, [])
        textes = _textes_pages(pdf_bytes)
        self.assertEqual(len(textes), 1)
        self.assertIn("Aucune piece dans ce dossier", textes[0])
        self.assertIn("Total des pieces : 0", textes[0])

    def test_piece_sans_nom(self):
        # Critere 4.8.6 : libelle exact, comptee dans le total.
        _creer_piece(
            self.dossier, "", Piece.SOURCE_COFFRE,
            _pdf_simple(["Scan"]), "scan.pdf",
            date_depot=_date(2026, 11, 5),
        )
        _creer_piece(
            self.dossier, "contrat.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["Contrat"]), "contrat.pdf",
            numero_bordereau=1, date_depot=_date(2026, 11, 1),
        )
        liste = obtenir_liste_pieces_ordonnee(self.dossier)
        self.assertEqual(
            [item["nom"] for item in liste],
            ["contrat.pdf", "Pièce sans nom (a renommer)"],
        )
        pdf_bytes, bordereau = generer_bundle_pdf(self.dossier)
        self.assertEqual(len(bordereau), 2)
        self.assertIn(
            "Pièce sans nom (a renommer)", _textes_pages(pdf_bytes)[0]
        )
        self.assertIn("Total des pieces : 2", _textes_pages(pdf_bytes)[0])

    def test_en_tete_complet(self):
        # Critere 4.8.1 : titre, date du jour, dossier, destinataire.
        _creer_piece(
            self.dossier, "contrat.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["Contrat"]), "contrat.pdf",
            numero_bordereau=1, date_depot=_date(2026, 11, 1),
        )
        pdf_bytes, _ = generer_bundle_pdf(self.dossier)
        garde = _textes_pages(pdf_bytes)[0]
        self.assertIn("BORDEREAU DE COMMUNICATION DE PIECES", garde)
        self.assertIn(
            tz_django.now().strftime("%d/%m/%Y"), garde
        )
        self.assertIn("Dossier licenciement test", garde)
        self.assertIn("Droit du travail et droit social", garde)
        self.assertIn("Casablanca", garde)
        self.assertIn("Maitre Avocat Test", garde)

    def test_aucune_mention_mahakim(self):
        # Critere 4.8.8 : aucune mention Mahakim ou e-Justice tant
        # qu'aucun test reel de depot n'a eu lieu.
        _creer_piece(
            self.dossier, "contrat.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["Contrat"]), "contrat.pdf",
            numero_bordereau=1, date_depot=_date(2026, 11, 1),
        )
        pdf_bytes, _ = generer_bundle_pdf(self.dossier)
        texte_complet = " ".join(_textes_pages(pdf_bytes))
        self.assertNotIn("Mahakim", texte_complet)
        self.assertNotIn("e-Justice", texte_complet)
        self.assertNotIn("conforme", texte_complet.lower())


class BundleTestCase(TestCase):
    """Bundle PDF : filigrane, numeros de page, exclusions, images."""

    def setUp(self):
        self.citoyen = _creer_citoyen()
        self.avocat = _creer_avocat()
        self.dossier = _creer_dossier(self.citoyen, self.avocat)

    def test_filigrane_sur_chaque_page_et_numeros_exact(self):
        # Critere 4.8.7 : un seul fichier, page de garde, sommaire,
        # filigrane "Piece n°X" sur chaque page fusionnee, numeros
        # de page exacts (la garde est la page 1).
        _creer_piece(
            self.dossier, "contrat.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["Contrat page 1", "Contrat page 2"]),
            "contrat.pdf",
            numero_bordereau=1, date_depot=_date(2026, 11, 1),
        )
        _creer_piece(
            self.dossier, "photo.jpg", Piece.SOURCE_COFFRE,
            _jpg_simple(), "photo.jpg",
            date_depot=_date(2026, 11, 2),
        )
        _creer_piece(
            self.dossier, "bulletin.pdf", Piece.SOURCE_COFFRE,
            _pdf_simple(["Bulletin"]), "bulletin.pdf",
            date_depot=_date(2026, 11, 3),
        )
        pdf_bytes, bordereau = generer_bundle_pdf(self.dossier)
        textes = _textes_pages(pdf_bytes)
        # 1 garde + 2 pages (piece 1) + 1 page (piece 2) + 1 page
        # (piece 3) = 5 pages.
        self.assertEqual(len(textes), 5)
        # Sommaire : numeros reels (garde = page 1).
        self.assertIn("Piece n°1", textes[0])
        self.assertIn("(p. 2)", textes[0])
        self.assertIn("Piece n°2", textes[0])
        self.assertIn("(p. 4)", textes[0])
        self.assertIn("Piece n°3", textes[0])
        self.assertIn("(p. 5)", textes[0])
        # Filigrane sur chaque page fusionnee.
        self.assertIn("Piece n°1", textes[1])
        self.assertIn("Piece n°1", textes[2])
        self.assertIn("Piece n°2", textes[3])
        self.assertIn("Piece n°3", textes[4])
        # Contenu des pieces present.
        self.assertIn("Contrat page 1", textes[1])
        self.assertIn("Contrat page 2", textes[2])
        self.assertIn("Bulletin", textes[4])
        self.assertEqual(
            [item["statut_bundle"] for item in bordereau],
            ["incluse", "incluse", "incluse"],
        )

    def test_image_jpg_incluse_avec_filigrane(self):
        _creer_piece(
            self.dossier, "photo.jpg", Piece.SOURCE_COFFRE,
            _jpg_simple(), "photo.jpg",
            date_depot=_date(2026, 11, 5),
        )
        pdf_bytes, bordereau = generer_bundle_pdf(self.dossier)
        textes = _textes_pages(pdf_bytes)
        self.assertEqual(len(textes), 2)
        self.assertIn("Piece n°1", textes[1])
        self.assertEqual(bordereau[0]["statut_bundle"], "incluse")

    def test_exclusions(self):
        # PDF protege, format non supporte, fichier corrompu et
        # fichier absent : listes dans le bordereau, exclues du
        # bundle, avec le motif.
        _creer_piece(
            self.dossier, "bon.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["Bon"]), "bon.pdf",
            numero_bordereau=1, date_depot=_date(2026, 11, 1),
        )
        _creer_piece(
            self.dossier, "protege.pdf", Piece.SOURCE_COFFRE,
            _pdf_chiffre(), "protege.pdf",
            date_depot=_date(2026, 11, 2),
        )
        _creer_piece(
            self.dossier, "notes.txt", Piece.SOURCE_COFFRE,
            b"texte brut", "notes.txt",
            date_depot=_date(2026, 11, 3),
        )
        _creer_piece(
            self.dossier, "corrompu.pdf", Piece.SOURCE_COFFRE,
            b"ceci n'est pas un pdf", "corrompu.pdf",
            date_depot=_date(2026, 11, 4),
        )
        piece_absente = _creer_piece(
            self.dossier, "absent.pdf", Piece.SOURCE_COFFRE,
            _pdf_simple(["Absent"]), "absent.pdf",
            date_depot=_date(2026, 11, 5),
        )
        piece_absente.fichier.delete(save=False)

        pdf_bytes, bordereau = generer_bundle_pdf(self.dossier)
        self.assertEqual(
            [item["statut_bundle"] for item in bordereau],
            [
                "incluse",
                "PDF protege",
                "format non supporte",
                "fichier corrompu",
                "fichier absent",
            ],
        )
        textes = _textes_pages(pdf_bytes)
        # 1 garde + 1 seule page incluse.
        self.assertEqual(len(textes), 2)
        self.assertIn("Exclue (PDF protege)", textes[0])
        self.assertIn("Exclue (format non supporte)", textes[0])
        self.assertIn("Exclue (fichier corrompu)", textes[0])
        self.assertIn("Exclue (fichier absent)", textes[0])
        self.assertIn("Total des pieces : 5", textes[0])


class VuesBordereauBundleTestCase(TestCase):
    """Vues API : acces au bordereau et telechargement du bundle."""

    def setUp(self):
        self.citoyen = _creer_citoyen()
        self.avocat = _creer_avocat(palier=2)
        self.dossier = _creer_dossier(self.citoyen, self.avocat)
        _creer_piece(
            self.dossier, "contrat.pdf", Piece.SOURCE_CHECK_LIST_F3,
            _pdf_simple(["Contrat"]), "contrat.pdf",
            numero_bordereau=1, date_depot=_date(2026, 11, 1),
        )
        _, self.cle_citoyen = JetonAPI.emettre(
            self.citoyen.utilisateur
        )
        _, self.cle_avocat = JetonAPI.emettre(
            self.avocat.utilisateur
        )

    def _entete(self, cle):
        return {"HTTP_AUTHORIZATION": f"Token {cle}"}

    def _url_bordereau(self, dossier_id=None):
        return f"/dossiers/api/{dossier_id or self.dossier.id}/bordereau/"

    def _url_bundle(self, dossier_id=None):
        return f"/dossiers/api/{dossier_id or self.dossier.id}/bundle/"

    def test_bordereau_citoyen_proprietaire_200(self):
        reponse = self.client.get(
            self._url_bordereau(), **self._entete(self.cle_citoyen)
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["total_pieces"], 1)
        self.assertEqual(donnees["pieces"][0]["nom"], "contrat.pdf")
        self.assertEqual(donnees["pieces"][0]["numero"], 1)
        self.assertEqual(donnees["mention"], "")

    def test_bordereau_avocat_destinataire_200(self):
        reponse = self.client.get(
            self._url_bordereau(), **self._entete(self.cle_avocat)
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["total_pieces"], 1)

    def test_bordereau_dossier_vide_mention(self):
        dossier_vide = _creer_dossier(
            self.citoyen, self.avocat
        )
        reponse = self.client.get(
            self._url_bordereau(dossier_vide.id),
            **self._entete(self.cle_citoyen),
        )
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["total_pieces"], 0)
        self.assertEqual(
            donnees["mention"], "Aucune piece dans ce dossier"
        )

    def test_bordereau_tiers_403(self):
        autre = _creer_citoyen("autre@example.com")
        _, cle_autre = JetonAPI.emettre(autre.utilisateur)
        reponse = self.client.get(
            self._url_bordereau(), **self._entete(cle_autre)
        )
        self.assertEqual(reponse.status_code, 403)

    def test_bordereau_sans_jeton_401(self):
        reponse = self.client.get(self._url_bordereau())
        self.assertEqual(reponse.status_code, 401)

    def test_bordereau_dossier_introuvable_404(self):
        reponse = self.client.get(
            self._url_bordereau(999999),
            **self._entete(self.cle_citoyen),
        )
        self.assertEqual(reponse.status_code, 404)

    def test_bundle_avocat_p2_accepte_200_et_journalise(self):
        reponse = self.client.get(
            self._url_bundle(), **self._entete(self.cle_avocat)
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse["Content-Type"], "application/pdf"
        )
        self.assertIn("bundle_pieces_", reponse["Content-Disposition"])
        textes = _textes_pages(reponse.content)
        self.assertEqual(len(textes), 2)
        self.assertIn("Piece n°1", textes[1])
        ligne = JournalHorodate.objects.filter(
            evenement=JournalHorodate.EVENEMENT_GENERATION_BUNDLE,
            dossier=self.dossier,
            acteur=self.avocat.utilisateur,
        ).first()
        self.assertIsNotNone(ligne)
        self.assertEqual(ligne.details["total_pieces"], 1)

    def test_bundle_avocat_palier_1_403(self):
        avocat_p1 = _creer_avocat("p1@example.com", palier=1)
        dossier_p1 = _creer_dossier(self.citoyen, avocat_p1)
        _, cle_p1 = JetonAPI.emettre(avocat_p1.utilisateur)
        reponse = self.client.get(
            self._url_bundle(dossier_p1.id), **self._entete(cle_p1)
        )
        self.assertEqual(reponse.status_code, 403)

    def test_bundle_autre_avocat_403(self):
        autre_avocat = _creer_avocat("autre@example.com", palier=2)
        _, cle_autre = JetonAPI.emettre(autre_avocat.utilisateur)
        reponse = self.client.get(
            self._url_bundle(), **self._entete(cle_autre)
        )
        self.assertEqual(reponse.status_code, 403)

    def test_bundle_citoyen_403(self):
        reponse = self.client.get(
            self._url_bundle(), **self._entete(self.cle_citoyen)
        )
        self.assertEqual(reponse.status_code, 403)

    def test_bundle_dossier_non_accepte_403(self):
        dossier_nouveau = _creer_dossier(
            self.citoyen, self.avocat, statut=DOSSIER_NOUVEAU
        )
        reponse = self.client.get(
            self._url_bundle(dossier_nouveau.id),
            **self._entete(self.cle_avocat),
        )
        self.assertEqual(reponse.status_code, 403)

    def test_bundle_compteur_expire_403(self):
        DossierF8.objects.filter(pk=self.dossier.pk).update(
            date_limite_acceptation=tz_django.now()
            - timedelta(hours=1)
        )
        self.dossier.refresh_from_db()
        self.assertTrue(self.dossier.compteur_expire)
        reponse = self.client.get(
            self._url_bundle(), **self._entete(self.cle_avocat)
        )
        self.assertEqual(reponse.status_code, 403)

    def test_bundle_sans_jeton_401(self):
        reponse = self.client.get(self._url_bundle())
        self.assertEqual(reponse.status_code, 401)
