"""Service deterministe du Passeport de preuves (Paquet dev3 n° 6).

- Zero IA generative a l'execution.
- Etat documentaire uniquement (jamais valeur probante, preuve legale
  ni horodatage certifie).
- Statuts fixes : Presente ; A verifier ou A completer ; Manquante.
- Aucun tiret cadratin ni demi-cadratin dans les textes utilisateur.
- Mots interdits : "garanti" et "rembourse" (et variantes).
"""

import re
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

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
from dossiers.models import Coffre, DossierF8, Piece
from dossiers.services_e2 import calculer_jauge_pret_a_plaider_e2
from dossiers.services_f8 import transmettre_dossier_f8
from journal.models import JournalHorodate

EVENEMENT_CHRONO_AJOUT = JournalHorodate.EVENEMENT_PP_FAIT_AJOUTE
EVENEMENT_CHRONO_MODIF = JournalHorodate.EVENEMENT_PP_FAIT_MODIFIE
EVENEMENT_PIECE_RATTACHEE = JournalHorodate.EVENEMENT_PP_PIECE_RATTACHEE
EVENEMENT_PASSEPORT_PARTAGE = JournalHorodate.EVENEMENT_PP_PARTAGE_F8

# Categories proposees pour rattacher une piece a un fait. Les
# categories generales passent avant celles du bail : une piece
# societe (statuts, proces-verbal) ne doit plus etre classee de
# force en contrat de bail.
CATEGORIES_RATTACHEMENT = [
    {"code_categorie": "statuts_societe", "libelle": "Statuts de la société"},
    {"code_categorie": "pv_assemblee", "libelle": "Procès-verbal d'assemblée"},
    {"code_categorie": "documents_societe", "libelle": "Documents de la société"},
    {"code_categorie": "contrat", "libelle": "Contrat"},
    {"code_categorie": "facture", "libelle": "Facture ou preuve de paiement"},
    {"code_categorie": "courrier", "libelle": "Courrier ou lettre"},
    {"code_categorie": "photo", "libelle": "Photo"},
    {"code_categorie": "autre", "libelle": "Autre document"},
    {"code_categorie": "contrat_bail", "libelle": "Contrat de bail"},
    {"code_categorie": "recus_loyer", "libelle": "Reçus de loyer"},
    {"code_categorie": "conge_bailleur", "libelle": "Congé du bailleur"},
    {"code_categorie": "messages_bailleur", "libelle": "Messages du bailleur"},
    {"code_categorie": "photos_logement", "libelle": "Photos du logement"},
]
LIBELLES_CATEGORIES_RATTACHEMENT = {
    categorie["code_categorie"]: categorie["libelle"]
    for categorie in CATEGORIES_RATTACHEMENT
}

_MOTIFS_INTERDITS = (
    re.compile(r"\bgaranti\w*\b", re.IGNORECASE),
    re.compile(r"\brembours\w*\b", re.IGNORECASE),
    re.compile(r"\bpreuve\s+l[eé]gale\b", re.IGNORECASE),
    re.compile(r"\bhorodatage\s+certifi[eé]\b", re.IGNORECASE),
    re.compile(r"\bvaleur\s+probante\b", re.IGNORECASE),
)


def _verifier_texte_documentaire(texte):
    """Verifie l'absence de mots/mentions interdits sur les textes utilisateur."""
    if not texte:
        return
    for motif in _MOTIFS_INTERDITS:
        if motif.search(texte):
            raise ValidationError(
                "Texte refuse : mention interdite detectee."
            )


def _enregistrer_journal(evenement, acteur, details, dossier=None):
    """Cree une ligne horodatee dans JournalHorodate (code evenement <= 30 car.)."""
    assert len(evenement) <= 30, f"Code evenement trop long : {evenement}"
    payload = dict(details or {})
    payload.setdefault("commission", 0)
    payload.setdefault("base_legale", "Loi n° 66-23, art. 143")
    return JournalHorodate.objects.create(
        evenement=evenement,
        acteur=acteur,
        details=payload,
        dossier=dossier,
    )


def creer_passeport_preuves(
    citoyen, titre, type_situation, domaine=None
):
    """Cree un nouveau PasseportPreuves pour le citoyen proprietaire."""
    _verifier_texte_documentaire(titre)
    passeport = PasseportPreuves.objects.create(
        citoyen=citoyen,
        titre=titre.strip(),
        type_situation=type_situation.strip(),
        domaine=domaine,
        statut=PasseportPreuves.STATUT_BROUILLON,
    )
    return passeport


@transaction.atomic
def enregistrer_fait_chronologique(
    passeport,
    acteur,
    date_fait,
    intitule,
    domaine=None,
    description="",
    ordre_affichage=0,
    fait=None,
):
    """Enregistre ou met a jour un fait chronologique et journalise l'action."""
    if passeport.statut == PasseportPreuves.STATUT_TRANSMIS:
        raise ValidationError(
            "Le passeport est verrouille apres transmission."
        )
    if acteur is not None and acteur.pk != passeport.citoyen.utilisateur_id:
        raise ValidationError(
            "Seul le citoyen proprietaire peut modifier la chronologie."
        )
    _verifier_texte_documentaire(intitule)
    _verifier_texte_documentaire(description)

    if fait is None:
        objet_fait = FaitChronologique.objects.create(
            passeport=passeport,
            date_fait=date_fait,
            ordre_affichage=ordre_affichage,
            intitule=intitule.strip(),
            description=(description or "").strip(),
            domaine=domaine or passeport.domaine,
        )
        evenement = EVENEMENT_CHRONO_AJOUT
    else:
        if fait.passeport_id != passeport.pk:
            raise ValidationError("Le fait n'appartient pas a ce passeport.")
        fait.date_fait = date_fait
        fait.ordre_affichage = ordre_affichage
        fait.intitule = intitule.strip()
        fait.description = (description or "").strip()
        fait.domaine = domaine or passeport.domaine
        fait.save()
        objet_fait = fait
        evenement = EVENEMENT_CHRONO_MODIF

    _enregistrer_journal(
        evenement=evenement,
        acteur=passeport.citoyen.utilisateur,
        details={
            "passeport_preuves_id": passeport.pk,
            "fait_id": objet_fait.pk,
            "date_fait": str(objet_fait.date_fait),
        },
        dossier=passeport.dossier_f8,
    )
    return objet_fait


@transaction.atomic
def rattacher_piece_au_fait(
    fait,
    piece,
    code_categorie="",
    statut_documentaire=STATUT_PRESENTE,
    note_documentaire="",
):
    """Rattache une piece existante (coffre ou dossier du citoyen) a un fait."""
    if statut_documentaire not in STATUTS_FIXES:
        raise ValidationError("Statut documentaire non autorise.")
    _verifier_texte_documentaire(note_documentaire)

    citoyen = fait.passeport.citoyen
    appartient_coffre = (
        piece.coffre is not None and piece.coffre.citoyen_id == citoyen.pk
    )
    appartient_dossier = (
        piece.dossier is not None and piece.dossier.citoyen_id == citoyen.pk
    )
    if not (appartient_coffre or appartient_dossier):
        raise ValidationError(
            "La piece doit appartenir au coffre ou au dossier du citoyen."
        )

    rattachement, _ = PiecePasseport.objects.update_or_create(
        fait=fait,
        piece=piece,
        defaults={
            "code_categorie": code_categorie or "",
            "statut_documentaire": statut_documentaire,
            "note_documentaire": (note_documentaire or "").strip(),
        },
    )

    _enregistrer_journal(
        evenement=EVENEMENT_PIECE_RATTACHEE,
        acteur=citoyen.utilisateur,
        details={
            "passeport_preuves_id": fait.passeport_id,
            "fait_id": fait.pk,
            "piece_id": piece.pk,
            "statut_documentaire": statut_documentaire,
        },
        dossier=fait.passeport.dossier_f8,
    )
    return rattachement


def obtenir_chronologie_ordonnee(passeport):
    """Retourne la chronologie deterministe des faits et de leurs pieces liees."""
    faits_qs = (
        FaitChronologique.objects.filter(passeport=passeport)
        .select_related("domaine")
        .prefetch_related("pieces_liees__piece__depot_coffre__domaine")
        .order_by("date_fait", "ordre_affichage", "cree_le", "pk")
    )
    chronologie = []
    for fait in faits_qs:
        rattachements = list(
            fait.pieces_liees.all().order_by("cree_le", "pk")
        )
        pieces_info = []
        for r in rattachements:
            depot = getattr(r.piece, "depot_coffre", None)
            pieces_info.append(
                {
                    "piece_id": r.piece.pk,
                    "nom_fichier": r.piece.nom_fichier,
                    "nature": r.piece.nature,
                    "date_depot": r.piece.date_depot,
                    "domaine_coffre": depot.domaine.nom if depot and depot.domaine else None,
                    "statut_documentaire": r.statut_documentaire,
                    "code_categorie": r.code_categorie,
                    "etat_documentaire": (
                        "Piece enregistree dans le coffre"
                        if r.piece.coffre_id
                        else "Piece rattachee au dossier"
                    ),
                }
            )
        chronologie.append(
            {
                "fait_id": fait.pk,
                "date_fait": fait.date_fait,
                "intitule": fait.intitule,
                "description": fait.description,
                "domaine": fait.domaine.nom if fait.domaine else None,
                "pieces": pieces_info,
            }
        )
    return chronologie


def cartographier_pieces_passeport(
    passeport,
    controles_f10=None,
    etapes_catalogue_b1=None,
    question=None,
    pacte_applicable=None,
    langue="fr",
):
    """Compare deterministement les categories attendues (points 4/5 corpus + B1)
    aux pieces presentes dans le coffre et rattachees au passeport.

    Statuts fixes uniquement :
    - Presente
    - A verifier ou A completer
    - Manquante

    Les etapes B1 sans piece ne fabriquent aucune categorie.
    """
    categories_attendues = extraire_categories_attendues(
        type_situation=passeport.type_situation,
        controles_f10=controles_f10,
        etapes_catalogue_b1=etapes_catalogue_b1,
        langue=langue,
    )
    if not categories_attendues:
        texte_situation = " ".join(
            str(x or "")
            for x in (
                passeport.type_situation,
                passeport.titre,
                passeport.domaine.slug if passeport.domaine else "",
                passeport.domaine.nom if passeport.domaine else "",
            )
        ).lower()
        if any(mot in texte_situation for mot in ("bail", "location", "logement")):
            categories_attendues = [
                {"code_categorie": "contrat_bail", "libelle": "Contrat de bail ou preuve d'occupation", "source_origine": "parcours_bail", "reference_origine": "bail"},
                {"code_categorie": "recus_loyer", "libelle": "Recus ou preuves de paiement du loyer", "source_origine": "parcours_bail", "reference_origine": "bail"},
                {"code_categorie": "conge_bailleur", "libelle": "Lettre de conge ou demande du bailleur", "source_origine": "parcours_bail", "reference_origine": "bail"},
                {"code_categorie": "messages_bailleur", "libelle": "Messages echanges avec le bailleur", "source_origine": "parcours_bail", "reference_origine": "bail"},
                {"code_categorie": "photos_logement", "libelle": "Photos du logement", "source_origine": "parcours_bail", "reference_origine": "bail"},
            ]

    rattachements = list(
        PiecePasseport.objects.filter(fait__passeport=passeport)
        .select_related("piece", "fait")
        .order_by("cree_le", "pk")
    )
    coffre = Coffre.objects.filter(citoyen=passeport.citoyen).first()
    pieces_coffre_ids = set(
        Piece.objects.filter(coffre=coffre).values_list("pk", flat=True)
    ) if coffre else set()

    rattachements_par_cat = {}
    for r in rattachements:
        if r.code_categorie:
            rattachements_par_cat.setdefault(r.code_categorie, []).append(r)

    elements = []
    for cat in categories_attendues:
        code_cat = cat["code_categorie"]
        lies = rattachements_par_cat.get(code_cat, [])
        if not lies:
            statut = STATUT_MANQUANTE
            pieces_associees = []
        else:
            pieces_associees = [r.piece.nom_fichier for r in lies]
            a_verifier = any(
                r.statut_documentaire == STATUT_A_VERIFIER_OU_A_COMPLETER
                or r.piece_id not in pieces_coffre_ids
                for r in lies
            )
            statut = (
                STATUT_A_VERIFIER_OU_A_COMPLETER
                if a_verifier
                else STATUT_PRESENTE
            )

        elements.append(
            {
                "code_categorie": code_cat,
                "libelle": cat["libelle"],
                "source_origine": cat["source_origine"],
                "reference_origine": cat["reference_origine"],
                "statut": statut,
                "pieces": pieces_associees,
            }
        )

    jauge_coherence = None
    if question is not None:
        jauge_coherence = calculer_jauge_pret_a_plaider_e2(
            citoyen=passeport.citoyen,
            question=question,
            dossier=passeport.dossier_f8,
            pacte_applicable=pacte_applicable,
            langue=langue,
        )

    codes_connus = {e["code_categorie"] for e in elements}
    for code_cat, lies in rattachements_par_cat.items():
        if code_cat in codes_connus:
            continue
        elements.append(
            {
                "code_categorie": code_cat,
                "libelle": LIBELLES_CATEGORIES_RATTACHEMENT.get(
                    code_cat, code_cat.replace("_", " ")
                ),
                "source_origine": "piece_rattachee",
                "reference_origine": code_cat,
                "statut": STATUT_PRESENTE,
                "pieces": [r.piece.nom_fichier for r in lies],
            }
        )

    return {
        "type_situation": passeport.type_situation,
        "categories": elements,
        "jauge_pret_a_plaider": jauge_coherence,
    }


@transaction.atomic
def verser_vers_dossier_f8(passeport, titre=None, textes_applicables=None):
    """Alimente ou cree le DossierF8 depuis la chronologie ordonnee du passeport.

    Respecte le modele DossierF8 (citoyen, titre, faits_resumes ; sans champ domaine).
    """
    if passeport.citoyen.utilisateur_id is None:
        raise ValidationError("Compte citoyen invalide.")

    chronologie = obtenir_chronologie_ordonnee(passeport)
    lignes_faits = []
    for item in chronologie:
        date_fait = item["date_fait"]
        date_affichee = (
            date_fait.strftime("%d/%m/%Y")
            if hasattr(date_fait, "strftime")
            else str(date_fait)
        )
        noms_pieces = ", ".join(p["nom_fichier"] for p in item["pieces"])
        if noms_pieces:
            lignes_faits.append(
                f"{date_affichee} : {item['intitule']} (Pieces : {noms_pieces})"
            )
        else:
            lignes_faits.append(f"{date_affichee} : {item['intitule']}")

    faits_resumes = "\n".join(lignes_faits) if lignes_faits else passeport.titre
    _verifier_texte_documentaire(faits_resumes)

    titre_dossier = (titre or passeport.titre).strip()[:200]
    _verifier_texte_documentaire(titre_dossier)

    if passeport.dossier_f8 is None:
        dossier = DossierF8.objects.create(
            citoyen=passeport.citoyen,
            titre=titre_dossier,
            faits_resumes=faits_resumes,
            textes_applicables=list(textes_applicables or []),
        )
        passeport.dossier_f8 = dossier
        passeport.save(update_fields=["dossier_f8", "modifie_le"])
    else:
        dossier = passeport.dossier_f8
        dossier.titre = titre_dossier
        dossier.faits_resumes = faits_resumes
        if textes_applicables is not None:
            dossier.textes_applicables = list(textes_applicables)
        dossier.save(
            update_fields=["titre", "faits_resumes", "textes_applicables", "modifie_le"]
        )

    if passeport.statut == PasseportPreuves.STATUT_BROUILLON:
        passeport.statut = PasseportPreuves.STATUT_PRET
        passeport.save(update_fields=["statut", "modifie_le"])

    return dossier


@transaction.atomic
def transmettre_passeport_preuves_f8(
    passeport, avocat, consentement_explicite
):
    """Transmet le dossier F8 lie a l'avocat via transmettre_dossier_f8
    avec consentement explicite et journalisation dans JournalHorodate.
    """
    if not consentement_explicite:
        return {
            "statut": "ERREUR",
            "message": "Le consentement explicite est obligatoire avant transmission.",
        }

    dossier = passeport.dossier_f8 or verser_vers_dossier_f8(passeport)
    resultat = transmettre_dossier_f8(
        dossier=dossier,
        avocat=avocat,
        citoyen=passeport.citoyen,
        consentement_explicite=consentement_explicite,
    )

    if resultat.get("statut") == "TRANSMIS":
        passeport.consentement_partage = True
        passeport.consentement_partage_date = timezone.now()
        passeport.statut = PasseportPreuves.STATUT_TRANSMIS
        passeport.save(
            update_fields=[
                "consentement_partage",
                "consentement_partage_date",
                "statut",
                "modifie_le",
            ]
        )
        _enregistrer_journal(
            evenement=EVENEMENT_PASSEPORT_PARTAGE,
            acteur=passeport.citoyen.utilisateur,
            details={
                "passeport_preuves_id": passeport.pk,
                "dossier_f8_id": dossier.pk,
                "avocat_id": avocat.pk,
                "consentement_explicite": True,
                "commission": 0,
                "base_legale": "Loi n° 66-23, art. 143",
            },
            dossier=dossier,
        )

    return resultat
