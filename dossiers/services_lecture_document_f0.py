"""Service deterministe de lecture de documents deposes avant F1 (lot F, F0)."""

from pathlib import Path
import re
import subprocess

from coffre.constantes import FORMATS_ACCEPTES, TAILLE_MAX_OCTETS

FORMATS_PDF = {"pdf"}
FORMATS_IMAGE = {"jpg", "jpeg", "png"}
FORMATS_TEXTE = {"txt"}
LANGUES_OCR_TESSERACT = "fra+ara"

MESSAGE_ECHEC_EXTRACTION_F0 = (
    "L'extraction automatique du texte a echoue ou n'a retourne aucun texte "
    "exploitable. Vous pouvez saisir ou coller le texte manuellement avant toute analyse."
)

MESSAGE_CONFIRMATION_REQUISE_F0 = (
    "Veuillez verifier, confirmer ou corriger le texte extrait avant toute analyse. "
    "Aucun chainage F1 n'est lance sans confirmation explicite."
)


def _normaliser_extension(nom_fichier):
    """Retourne l'extension en minuscules sans point."""
    ext = Path(str(nom_fichier or "")).suffix.lower().lstrip(".")
    return ext


def _extraire_texte_pdf(chemin_fichier):
    """Extrait le texte d'un PDF numerique via pypdf."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return "", "pypdf_indisponible"

    try:
        lecteur = PdfReader(str(chemin_fichier))
        pages = [page.extract_text() or "" for page in lecteur.pages]
        texte = "\n".join(p.strip() for p in pages if p and p.strip()).strip()
        if not texte:
            return "", "texte_pdf_vide"
        return texte, None
    except Exception:
        return "", "erreur_lecture_pdf"


def _extraire_texte_image_ocr(chemin_fichier, langues_ocr=LANGUES_OCR_TESSERACT):
    """Extrait le texte d'une image ou scan via Pillow et le binaire local tesseract."""
    try:
        from PIL import Image
    except ImportError:
        return "", "pillow_indisponible"

    try:
        with Image.open(str(chemin_fichier)) as img:
            img.verify()
    except Exception:
        return "", "image_invalide"

    try:
        proc = subprocess.run(
            [
                "tesseract",
                str(chemin_fichier),
                "stdout",
                "-l",
                langues_ocr,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except FileNotFoundError:
        return "", "tesseract_non_installe"
    except subprocess.TimeoutExpired:
        return "", "delai_ocr_depasse"
    except Exception:
        return "", "erreur_sous_processus_ocr"

    if proc.returncode != 0:
        return "", "echec_tesseract"

    texte = (proc.stdout or "").strip()
    if not texte:
        return "", "texte_ocr_vide"
    return texte, None


def _extraire_texte_brut(chemin_fichier):
    """Lit un fichier texte brut encodage UTF-8 avec repli latin-1."""
    try:
        contenu = Path(str(chemin_fichier)).read_bytes()
    except Exception:
        return "", "erreur_lecture_fichier"

    for encodage in ("utf-8", "latin-1"):
        try:
            texte = contenu.decode(encodage).strip()
            if texte:
                return texte, None
            return "", "texte_vide"
        except UnicodeDecodeError:
            continue
    return "", "decodage_impossible"


def extraire_texte_document_f0(
    chemin_fichier,
    nom_fichier=None,
    taille_octets=None,
    langues_ocr=LANGUES_OCR_TESSERACT,
):
    """Extrait le texte d'un document depose et prepare l'etape de confirmation utilisateur."""
    chemin = Path(str(chemin_fichier or ""))
    nom_effectif = nom_fichier or chemin.name
    extension = _normaliser_extension(nom_effectif)

    taille_reelle = taille_octets
    if taille_reelle is None and chemin.exists():
        try:
            taille_reelle = chemin.stat().st_size
        except OSError:
            taille_reelle = None

    if taille_reelle is not None and taille_reelle > TAILLE_MAX_OCTETS:
        return {
            "succes": False,
            "methode": None,
            "extension": extension,
            "texte_extrait": "",
            "confirmation_requise": True,
            "autorise_chainage_f1": False,
            "saisie_manuelle_proposee": True,
            "erreur_code": "taille_max_depassee",
            "message": MESSAGE_ECHEC_EXTRACTION_F0,
        }

    if extension not in FORMATS_ACCEPTES:
        return {
            "succes": False,
            "methode": None,
            "extension": extension,
            "texte_extrait": "",
            "confirmation_requise": True,
            "autorise_chainage_f1": False,
            "saisie_manuelle_proposee": True,
            "erreur_code": "format_non_accepte",
            "message": MESSAGE_ECHEC_EXTRACTION_F0,
        }

    if not chemin.exists():
        return {
            "succes": False,
            "methode": None,
            "extension": extension,
            "texte_extrait": "",
            "confirmation_requise": True,
            "autorise_chainage_f1": False,
            "saisie_manuelle_proposee": True,
            "erreur_code": "fichier_introuvable",
            "message": MESSAGE_ECHEC_EXTRACTION_F0,
        }

    if extension in FORMATS_PDF:
        methode = "pypdf"
        texte, erreur = _extraire_texte_pdf(chemin)
    elif extension in FORMATS_IMAGE:
        methode = "tesseract_ocr"
        texte, erreur = _extraire_texte_image_ocr(chemin, langues_ocr=langues_ocr)
    elif extension in FORMATS_TEXTE:
        methode = "texte_brut"
        texte, erreur = _extraire_texte_brut(chemin)
    else:
        return {
            "succes": False,
            "methode": None,
            "extension": extension,
            "texte_extrait": "",
            "confirmation_requise": True,
            "autorise_chainage_f1": False,
            "saisie_manuelle_proposee": True,
            "erreur_code": "extracteur_non_disponible",
            "message": MESSAGE_ECHEC_EXTRACTION_F0,
        }

    texte_propre = re.sub(r"[ \t]+", " ", texte or "").strip()
    if erreur or not texte_propre:
        return {
            "succes": False,
            "methode": methode,
            "extension": extension,
            "texte_extrait": "",
            "confirmation_requise": True,
            "autorise_chainage_f1": False,
            "saisie_manuelle_proposee": True,
            "erreur_code": erreur or "texte_vide",
            "message": MESSAGE_ECHEC_EXTRACTION_F0,
        }

    return {
        "succes": True,
        "methode": methode,
        "extension": extension,
        "texte_extrait": texte_propre,
        "confirmation_requise": True,
        "autorise_chainage_f1": False,
        "saisie_manuelle_proposee": True,
        "erreur_code": None,
        "message": MESSAGE_CONFIRMATION_REQUISE_F0,
    }


def valider_texte_pour_chainage_f1(
    resultat_extraction,
    texte_utilisateur_confirme=None,
    utilisateur_a_confirme=False,
):
    """Valide ou rejette le passage vers F1 (Traducteur d'actes).

    Aucun chainage F1 n'est autorise tant que l'utilisateur n'a pas explicitement
    confirme le texte extrait ou saisi manuellement.
    """
    if not isinstance(resultat_extraction, dict):
        return {
            "autorise_chainage_f1": False,
            "texte_a_traduire": "",
            "saisie_manuelle_proposee": True,
            "message": MESSAGE_ECHEC_EXTRACTION_F0,
        }

    texte_final = (
        texte_utilisateur_confirme
        if texte_utilisateur_confirme is not None
        else resultat_extraction.get("texte_extrait", "")
    )
    texte_nettoye = re.sub(r"[ \t]+", " ", str(texte_final or "")).strip()

    if not utilisateur_a_confirme:
        return {
            "autorise_chainage_f1": False,
            "texte_a_traduire": "",
            "saisie_manuelle_proposee": True,
            "message": MESSAGE_CONFIRMATION_REQUISE_F0,
        }

    if not texte_nettoye:
        return {
            "autorise_chainage_f1": False,
            "texte_a_traduire": "",
            "saisie_manuelle_proposee": True,
            "message": MESSAGE_ECHEC_EXTRACTION_F0,
        }

    return {
        "autorise_chainage_f1": True,
        "texte_a_traduire": texte_nettoye,
        "saisie_manuelle_proposee": False,
        "message": None,
    }
