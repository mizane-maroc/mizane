"""Page redacteur d'actes : modeles Mizane actifs et, pour l'avocat
connecte, ses modeles personnels."""
import io
import re
import tempfile
from pathlib import Path

from django.http import HttpResponse
from django.shortcuts import render
from django.utils.text import slugify

from corpus.models import ModeleActe, ModelePersonnelAvocat
from corpus.views_modeles_personnels import avocat_connecte
from dossiers.services_lecture_document_f0 import extraire_texte_document_f0

# Correspondance entre les variables des modeles (anciens modeles
# 1-4 : nom_expediteur, objet_du_litige... ; modeles bilingues 5-8 :
# nom, objet...) et les champs du formulaire du redacteur. Sans
# cette table, le texte genere gardait les placeholders bruts.
ALIAS_VARIABLES = {
    "nom_expediteur": "nom",
    "nom_requerant": "nom",
    "nom_partie": "nom",
    "nom_avocat": "nom",
    "signature": "nom",
    "adresse_expediteur": "adresse",
    "adresse_requerant": "adresse",
    "nom_destinataire": "destinataire_nom",
    "nom_partie_adverse": "destinataire_nom",
    "adresse_destinataire": "destinataire_adresse",
    "adresse_partie_adverse": "destinataire_adresse",
    "objet_du_litige": "objet",
    "objet_de_la_requete": "objet",
    "demande_precise": "demande",
    "demandes": "demande",
    "liste_des_pieces": "pieces",
}

CHAMPS_FORMULAIRE = (
    "modele",
    "langue_modele",
    "nom",
    "adresse",
    "ville",
    "date",
    "objet",
    "destinataire_nom",
    "destinataire_adresse",
    "demande",
    "delai",
    "tribunal",
    "numero_dossier",
    "qualite_partie",
    "arguments",
    "moyens",
    "acte_adverse",
    "faits",
    "pieces",
    "en_tete_nom",
    "en_tete_adresse",
    "en_tete_telephone",
    "en_tete_courriel",
    "en_tete_barreau",
)

# Bloc en-tete du cabinet, prefixe a chaque acte genere (tous
# modeles, y compris personnels). Les valeurs vides laissent le
# placeholder {en_tete_...} en place, signale comme variable non
# remplie. L'adresse postale n'existe pas dans le profil avocat :
# la ville sert d'adresse, sans rien inventer.
BLOC_EN_TETE_CABINET = (
    "{en_tete_nom}\n"
    "{en_tete_adresse}\n"
    "Tél. : {en_tete_telephone}, Courriel : {en_tete_courriel}\n"
    "Barreau : {en_tete_barreau}"
)

# Mention obligatoire : affichee avant les boutons de
# telechargement et incluse a la fin des exports .docx et .pdf.
MENTION_EXPORT = (
    "Document généré depuis un modèle vérifié au BO. "
    "L'avocat demeure seul auteur et responsable après relecture."
)


def _prefill_en_tete(valeurs, avocat, utilisateur):
    """Pre-remplit les champs de l'en-tete du cabinet depuis le
    profil de l'avocat connecte (nom, ville, barreau) et son
    compte (telephone, courriel). Ne remplit que les champs
    vides : une valeur saisie dans le formulaire garde toujours
    la priorite. Sans avocat connecte, rien n'est pre-rempli."""
    if avocat is None:
        return
    defauts = {
        "en_tete_nom": avocat.nom_complet,
        "en_tete_adresse": avocat.ville,
        "en_tete_telephone": getattr(utilisateur, "telephone", ""),
        "en_tete_courriel": getattr(utilisateur, "email", ""),
        "en_tete_barreau": avocat.barreau,
    }
    for cle, valeur in defauts.items():
        if not (valeurs.get(cle) or "").strip():
            valeurs[cle] = (valeur or "").strip()


def _dedupliquer_delai(texte):
    """Effondre une repetition du delai : quand la demande saisie
    contient deja "dans un delai de 15 jours", le modele ajoute
    "dans un delai de {delai} jours" juste apres. On garde une
    seule occurrence, celle du champ delai. Meme schema en arabe
    ("في أجل X يوما" repete)."""
    texte = re.sub(
        r"dans un délai de [^,]+, dans un délai de (\d+) jours",
        r"dans un délai de \1 jours",
        texte,
    )
    texte = re.sub(
        r"في أجل [^،]+، في أجل (\d+) يوما",
        r"في أجل \1 يوما",
        texte,
    )
    return texte


def _nom_fichier_acte(modele, extension):
    """Nom de fichier sur en ASCII pour l'export : acte-<type>
    (ou acte-personnel pour un modele personnel)."""
    type_acte = getattr(modele, "type_acte", "") or ""
    base = slugify(f"acte-{type_acte}").replace("_", "-") or "acte"
    return f"{base}.{extension}"


def _generer_docx_acte(texte):
    """Export .docx modifiable : un paragraphe par ligne de
    l'acte, mention obligatoire a la fin."""
    from docx import Document

    document = Document()
    for ligne in texte.split("\n"):
        document.add_paragraph(ligne)
    document.add_paragraph("")
    paragraphe_mention = document.add_paragraph()
    mention = paragraphe_mention.add_run(MENTION_EXPORT)
    mention.italic = True
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _generer_pdf_acte(texte):
    """Export .pdf : un paragraphe par ligne de l'acte, mention
    obligatoire a la fin. Les lignes en arabe passent par le
    support police arabe existant (ligatures et ordre droite a
    gauche), les lignes en francais gardent Helvetica."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape

    from communs.pdf_arabe import (
        contient_arabe,
        enregistrer_police_arabe_reportlab,
        formater_paragraphe_arabe_pdf,
    )

    police_arabe = enregistrer_police_arabe_reportlab()
    largeur = A4[0] - 40 * mm
    style_fr = ParagraphStyle(
        "acte-fr", fontName="Helvetica", fontSize=11, leading=15
    )
    style_fr_italique = ParagraphStyle(
        "acte-fr-italique",
        fontName="Helvetica-Oblique",
        fontSize=10,
        leading=14,
    )
    style_ar = ParagraphStyle(
        "acte-ar", fontName=police_arabe, fontSize=11, leading=16
    )
    histoire = []
    for ligne in texte.split("\n"):
        if not ligne.strip():
            histoire.append(Spacer(1, 6))
            continue
        if contient_arabe(ligne):
            histoire.append(
                Paragraph(
                    formater_paragraphe_arabe_pdf(
                        ligne, largeur, police_arabe, 11
                    ),
                    style_ar,
                )
            )
        else:
            histoire.append(Paragraph(escape(ligne), style_fr))
    histoire.append(Spacer(1, 12))
    histoire.append(Paragraph(escape(MENTION_EXPORT), style_fr_italique))
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    document.build(histoire)
    return buffer.getvalue()


def _remplir_variables(texte, valeurs):
    """Remplit les variables {nom} du modele avec les champs du
    formulaire. Une valeur vide laisse le placeholder en place
    (signale ensuite comme variable non remplie). Une valeur qui
    se termine par le meme signe de ponctuation que celui qui
    suit le placeholder dans le modele perd ce signe en trop :
    "facture impayee." suivi de "." ne donne plus "impayee..".
    """

    def remplacement(morceau):
        variable = morceau.group(1)
        cle = ALIAS_VARIABLES.get(variable, variable)
        valeur = (valeurs.get(cle) or "").strip()
        if not valeur:
            return morceau.group(0)
        suivant = texte[morceau.end() : morceau.end() + 1]
        if suivant in (".", ",") and valeur.endswith(suivant):
            valeur = valeur[: -len(suivant)].rstrip()
        return valeur

    rempli = re.sub(r"\{(\w+)\}", remplacement, texte)
    # Filet de securite : aucun point double ne survit dans
    # l'acte genere, meme si la valeur contenait deja "..".
    rempli = re.sub(r"\.{2,}", ".", rempli)
    return rempli


def _variables_non_remplies(texte):
    return sorted(set(re.findall(r"\{(\w+)\}", texte or "")))


def _contient_latin(texte):
    return re.search(r"[A-Za-z]{3,}", texte or "") is not None


def _extraire_fichier(fichier):
    suffixe = Path(fichier.name).suffix
    with tempfile.NamedTemporaryFile(suffix=suffixe, delete=False) as tmp:
        for bloc in fichier.chunks():
            tmp.write(bloc)
        chemin = tmp.name
    try:
        return extraire_texte_document_f0(chemin)
    finally:
        Path(chemin).unlink(missing_ok=True)


def page_redacteur(request):
    modeles = ModeleActe.objects.filter(statut="actif")
    avocat = avocat_connecte(request)
    modeles_personnels = (
        ModelePersonnelAvocat.objects.filter(
            avocat=avocat,
            statut_activation=ModelePersonnelAvocat.ACTIVATION_ACTIF,
        )
        if avocat is not None
        else ModelePersonnelAvocat.objects.none()
    )
    apercu = ""
    message = ""
    valeurs = {cle: request.POST.get(cle, "") for cle in CHAMPS_FORMULAIRE}
    if request.method == "GET":
        _prefill_en_tete(valeurs, avocat, request.user)
    if request.method == "GET":
        choix_get = request.GET.get("modele", "")
        if choix_get.isdigit() and modeles.filter(id=choix_get).exists():
            valeurs["modele"] = choix_get
        else:
            type_get = request.GET.get("type", "")
            if type_get:
                premier = modeles.filter(type_acte=type_get).order_by("id").first()
                if premier is not None:
                    valeurs["modele"] = str(premier.id)
    confirmation_requise = False
    if request.method == "POST" and request.POST.get("action") == "extraire":
        fichier = request.FILES.get("fichier_pieces")
        if fichier is None:
            message = "Choisis un fichier, une photo ou un scan."
        else:
            resultat = _extraire_fichier(fichier)
            if resultat.get("succes") and resultat.get("texte_extrait", "").strip():
                ajout = f"Document joint : {fichier.name}\n{resultat['texte_extrait'].strip()}"
                valeurs["pieces"] = (valeurs["pieces"].strip() + "\n\n" + ajout).strip()
                confirmation_requise = True
                message = "Texte lu et ajouté aux pièces. Vérifie ou corrige, confirme, puis prépare l'acte."
            else:
                message = "Lecture impossible. Écris les pièces manuellement ou joins une photo plus nette."
    elif request.method == "POST":
        if request.POST.get("extraction_en_cours") == "1" and request.POST.get("confirmation_texte") != "1":
            confirmation_requise = True
            message = "Confirme le texte lu avant de préparer l'acte."
        else:
            choix = request.POST.get("modele", "")
            texte = None
            modele_export = None
            if choix.startswith("perso-") and avocat is not None:
                modele_perso = modeles_personnels.filter(
                    id=choix.removeprefix("perso-")
                ).first()
                if modele_perso is not None:
                    texte = modele_perso.texte
                    modele_export = modele_perso
            else:
                modele = modeles.filter(id=choix).first()
                if modele is not None:
                    modele_export = modele
                    if (
                        request.POST.get("langue_modele") == "ar"
                        and modele.texte_modele_ar.strip()
                    ):
                        texte = modele.texte_modele_ar
                    else:
                        texte = modele.texte_modele
            if texte is not None:
                apercu = _remplir_variables(texte, valeurs)
                apercu = _dedupliquer_delai(apercu)
                en_tete = _remplir_variables(
                    BLOC_EN_TETE_CABINET, valeurs
                )
                apercu = f"{en_tete}\n\n{apercu}"
                manquantes = _variables_non_remplies(apercu)
                if manquantes:
                    message = (
                        "Texte préparé, mais des variables restent vides : "
                        + ", ".join(manquantes)
                        + ". Complète les champs correspondants avant "
                        "d'utiliser l'acte."
                    )
                if request.POST.get("langue_modele") == "ar" and any(
                    _contient_latin(valeurs.get(cle, ""))
                    for cle in ("faits", "objet", "demande", "pieces")
                ):
                    notice = (
                        "Texte libre saisi en français (faits, objet, "
                        "demande ou pièces) : il n'est pas traduit "
                        "automatiquement dans le modèle arabe. "
                        "Vérifie-le avant d'utiliser l'acte. Les noms "
                        "propres (tribunal, ville, noms) restent tels "
                        "que saisis : ce n'est pas une erreur."
                    )
                    message = f"{message} {notice}".strip() if message else notice
                action = request.POST.get("action", "")
                if action == "telecharger_docx":
                    reponse = HttpResponse(
                        _generer_docx_acte(apercu),
                        content_type=(
                            "application/vnd.openxmlformats-"
                            "officedocument.wordprocessingml.document"
                        ),
                    )
                    reponse["Content-Disposition"] = (
                        'attachment; filename="'
                        + _nom_fichier_acte(modele_export, "docx")
                        + '"'
                    )
                    return reponse
                if action == "telecharger_pdf":
                    reponse = HttpResponse(
                        _generer_pdf_acte(apercu),
                        content_type="application/pdf",
                    )
                    reponse["Content-Disposition"] = (
                        'attachment; filename="'
                        + _nom_fichier_acte(modele_export, "pdf")
                        + '"'
                    )
                    return reponse
    return render(
        request,
        "corpus/redacteur.html",
        {
            "modeles": modeles,
            "modeles_personnels": modeles_personnels,
            "apercu": apercu,
            "message": message,
            "valeurs": valeurs,
            "confirmation_requise": confirmation_requise,
        },
    )
