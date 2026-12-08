"""Bordereau de communication de pieces et bundle PDF (lot 3,
section 4.8 du cahier des charges).

Genere a partir d'un DossierF8 existant (dossiers.models) : le
bordereau liste les pieces reelles du dossier, dans l'ordre fixe
(check-list F3 d'abord, puis les autres par date de depot), et le
bundle PDF fusionne les pieces avec le filigrane "Piece n°X" en
haut a droite de chaque page. Aucune piece inventee, aucune
mention Mahakim ou e-Justice.

Adaptation du code propose du lot 3 a nos modeles, avec trois
correctifs : le filigrane fusionne la premiere page du calque
(calque.pages[0], pas la liste), les images prennent leur premiere
page (reader.pages[0]), et les numeros de page du sommaire sont
decales du nombre de pages de la garde, toujours (la page 1 est
la garde, donc "Piece n°1 (p. 1)" etait faux d'une page).
"""
import io
from datetime import date

from django.db.models import F
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from comptes.models import nettoyer_texte_simple
from dossiers.models import DossierF8, Piece

FORMATS_IMAGES_ACCEPTES = (".jpg", ".jpeg", ".png")
NOM_PIECE_SANS_NOM = "Pièce sans nom (a renommer)"
DATE_NON_RENSEIGNEE = "date non renseignée"


def obtenir_liste_pieces_ordonnee(dossier: DossierF8) -> list[dict]:
    """Pieces du dossier dans l'ordre fixe de la section 4.8.

    1. Pieces de la check-list F3 d'abord, dans l'ordre fixe de la
       check-list (numero_bordereau, NULL en dernier), puis par date
       de depot et par id.
    2. Pieces du coffre-fort et du dossier F8 ensuite, par date de
       depot croissante (NULL en dernier, pour que SQLite et
       PostgreSQL donnent le meme ordre), puis par id.
    3. Numerotation continue de 1 a N sans trou.
    """
    pieces_f3 = list(
        dossier.pieces.filter(source=Piece.SOURCE_CHECK_LIST_F3)
        .order_by(
            F("numero_bordereau").asc(nulls_last=True),
            F("date_depot").asc(nulls_last=True),
            "id",
        )
    )
    autres_pieces = list(
        dossier.pieces.exclude(source=Piece.SOURCE_CHECK_LIST_F3)
        .order_by(
            F("date_depot").asc(nulls_last=True),
            "id",
        )
    )

    toutes_pieces = pieces_f3 + autres_pieces
    liste_bordereau = []

    for index, piece in enumerate(toutes_pieces, start=1):
        nom_affiche = (
            piece.nom_fichier.strip()
            if piece.nom_fichier and piece.nom_fichier.strip()
            else NOM_PIECE_SANS_NOM
        )
        date_str = (
            piece.date_depot.strftime("%d/%m/%Y")
            if piece.date_depot
            else DATE_NON_RENSEIGNEE
        )
        liste_bordereau.append(
            {
                "numero": index,
                "piece_obj": piece,
                "nom": nom_affiche,
                "source": piece.get_source_display(),
                "date_depot": date_str,
            }
        )

    return liste_bordereau


def _creer_page_garde_et_sommaire(
    dossier: DossierF8, liste_pieces: list[dict], details_pages: list[dict]
) -> io.BytesIO:
    """Page de garde "Bordereau de communication de pieces" et
    sommaire : titre, date du jour, dossier, destinataire, puis une
    ligne par piece avec sa page de debut dans le bundle."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    largeur, hauteur = A4

    def dessiner_entete(y_depart: float) -> float:
        c.setFont("Helvetica-Bold", 14)
        c.drawString(
            20 * mm, y_depart, "BORDEREAU DE COMMUNICATION DE PIECES"
        )

        c.setFont("Helvetica", 10)
        y = y_depart - 8 * mm
        c.drawString(
            20 * mm,
            y,
            f"Date de generation : {date.today().strftime('%d/%m/%Y')}",
        )
        y -= 6 * mm
        if dossier.specialite:
            libelle_dossier = (
                f"Dossier : {dossier.titre} "
                f"({dossier.specialite} - {dossier.ville})"
            )
        else:
            libelle_dossier = (
                f"Dossier : {dossier.titre} ({dossier.ville})"
            )
        c.drawString(20 * mm, y, libelle_dossier)
        y -= 6 * mm
        c.drawString(
            20 * mm,
            y,
            f"Destinataire : Maitre "
            f"{nettoyer_texte_simple(dossier.avocat.nom_complet)}",
        )
        y -= 8 * mm
        c.line(20 * mm, y, largeur - 20 * mm, y)
        return y - 8 * mm

    y = dessiner_entete(hauteur - 25 * mm)

    if not liste_pieces:
        c.setFont("Helvetica-Bold", 11)
        c.drawString(20 * mm, y, "Aucune piece dans ce dossier")
        y -= 8 * mm
        c.setFont("Helvetica", 10)
        c.drawString(20 * mm, y, "Total des pieces : 0")
    else:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(20 * mm, y, "N°")
        c.drawString(32 * mm, y, "Designation de la piece")
        c.drawString(125 * mm, y, "Source")
        c.drawString(165 * mm, y, "Date / Page")
        y -= 6 * mm
        c.line(20 * mm, y, largeur - 20 * mm, y)
        y -= 6 * mm

        c.setFont("Helvetica", 9)
        for item, info_page in zip(liste_pieces, details_pages):
            if y < 35 * mm:
                c.showPage()
                y = dessiner_entete(hauteur - 25 * mm)
                c.setFont("Helvetica", 9)

            nom_court = (
                item["nom"][:52] + "..."
                if len(item["nom"]) > 55
                else item["nom"]
            )
            c.drawString(20 * mm, y, f"Piece n°{item['numero']}")
            c.drawString(35 * mm, y, nom_court)
            c.drawString(125 * mm, y, item["source"])

            info_droite = f"{item['date_depot']}"
            if info_page.get("page_debut"):
                info_droite += f" (p. {info_page['page_debut']})"
            elif info_page.get("exclusion"):
                info_droite = f"Exclue ({info_page['exclusion']})"

            c.drawString(165 * mm, y, info_droite)
            y -= 6 * mm

        y -= 6 * mm
        c.line(20 * mm, y, largeur - 20 * mm, y)
        y -= 7 * mm
        c.setFont("Helvetica-Bold", 10)
        c.drawString(
            20 * mm, y, f"Total des pieces : {len(liste_pieces)}"
        )

    # Avertissement obligatoire en pied de page.
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(
        20 * mm,
        18 * mm,
        "Ce bordereau enumere les pieces presentes dans le dossier "
        "a la date indiquee. Verifie chaque piece avant toute "
        "transmission.",
    )
    c.save()
    buffer.seek(0)
    return buffer


def _creer_calque_filigrane(
    numero_piece: int, largeur: float, hauteur: float
) -> PdfReader:
    """Page transparente avec le filigrane discret "Piece n°X" en
    haut a droite."""
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=(largeur, hauteur))
    c.setFont("Helvetica-Bold", 9)
    c.setFillColorRGB(0.25, 0.25, 0.25)
    c.drawRightString(
        largeur - 15 * mm, hauteur - 12 * mm, f"Piece n°{numero_piece}"
    )
    c.save()
    packet.seek(0)
    return PdfReader(packet)


def _convertir_image_en_pdf(fichier_image) -> io.BytesIO:
    """Convertit une image JPG/PNG en page PDF, sans alterer le
    contenu."""
    img = Image.open(fichier_image)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    pdf_bytes = io.BytesIO()
    img.save(pdf_bytes, format="PDF")
    pdf_bytes.seek(0)
    return pdf_bytes


def generer_bundle_pdf(dossier: DossierF8) -> tuple[bytes, list[dict]]:
    """Bundle PDF complet (page de garde + sommaire + pieces
    fusionnees avec filigrane) et liste structuree du bordereau.

    Les numeros de page du sommaire sont les numeros reels dans le
    fichier final : la garde vient en premier, donc chaque debut de
    piece est decale du nombre de pages de la garde. La boucle
    converge en deux passages au plus (seuls les numeros changent,
    le nombre de lignes du sommaire ne change pas).
    """
    liste_pieces = obtenir_liste_pieces_ordonnee(dossier)
    writer_pieces = PdfWriter()
    details_pages = []
    page_courante_pieces = 1

    for item in liste_pieces:
        piece_obj = item["piece_obj"]
        numero = item["numero"]

        if not piece_obj.fichier or not piece_obj.fichier.name:
            details_pages.append({"exclusion": "fichier absent"})
            continue

        nom_lower = piece_obj.fichier.name.lower()
        try:
            if not piece_obj.fichier.storage.exists(
                piece_obj.fichier.name
            ):
                details_pages.append({"exclusion": "fichier absent"})
                continue
            if nom_lower.endswith(".pdf"):
                reader = PdfReader(piece_obj.fichier.open("rb"))
                if reader.is_encrypted:
                    details_pages.append({"exclusion": "PDF protege"})
                    continue

                nb_pages = len(reader.pages)
                for page in reader.pages:
                    largeur = float(page.mediabox.width)
                    hauteur = float(page.mediabox.height)
                    calque = _creer_calque_filigrane(
                        numero, largeur, hauteur
                    )
                    page.merge_page(calque.pages[0])
                    writer_pieces.add_page(page)

                details_pages.append(
                    {
                        "page_debut": page_courante_pieces,
                        "nb_pages": nb_pages,
                    }
                )
                page_courante_pieces += nb_pages

            elif nom_lower.endswith(FORMATS_IMAGES_ACCEPTES):
                pdf_img_buf = _convertir_image_en_pdf(
                    piece_obj.fichier.open("rb")
                )
                reader = PdfReader(pdf_img_buf)
                page = reader.pages[0]
                largeur = float(page.mediabox.width)
                hauteur = float(page.mediabox.height)
                calque = _creer_calque_filigrane(
                    numero, largeur, hauteur
                )
                page.merge_page(calque.pages[0])
                writer_pieces.add_page(page)

                details_pages.append(
                    {"page_debut": page_courante_pieces, "nb_pages": 1}
                )
                page_courante_pieces += 1
            else:
                details_pages.append(
                    {"exclusion": "format non supporte"}
                )
        except Exception:
            details_pages.append({"exclusion": "fichier corrompu"})

    # Generation de la page de garde + sommaire, avec les numeros
    # de page reels (decalage = nombre de pages de la garde).
    decalage = 0
    garde_buf = None
    for _ in range(3):
        garde_buf = _creer_page_garde_et_sommaire(
            dossier, liste_pieces, details_pages
        )
        nb_pages_garde = len(PdfReader(garde_buf).pages)
        if decalage == nb_pages_garde:
            break
        delta = nb_pages_garde - decalage
        for info in details_pages:
            if "page_debut" in info:
                info["page_debut"] += delta
        decalage = nb_pages_garde

    reader_garde = PdfReader(garde_buf)

    # Assemblage final deterministe.
    writer_final = PdfWriter()
    for p in reader_garde.pages:
        writer_final.add_page(p)
    for p in writer_pieces.pages:
        writer_final.add_page(p)

    sortie_finale = io.BytesIO()
    writer_final.write(sortie_finale)
    sortie_finale.seek(0)

    bordereau_json = [
        {
            "numero": item["numero"],
            "nom": item["nom"],
            "source": item["source"],
            "date_depot": item["date_depot"],
            "statut_bundle": (
                "incluse"
                if "page_debut" in info
                else info.get("exclusion", "exclue")
            ),
        }
        for item, info in zip(liste_pieces, details_pages)
    ]

    return sortie_finale.getvalue(), bordereau_json
