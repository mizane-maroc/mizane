"""Point H7 (Lot H) : bibliotheque privee de modeles et clauses du cabinet (palier 3).

- Reserve exclusivement aux avocats de palier 3 (`PALIER_3`) ;
- Variantes privees rattachees a un modele verifie au BO ;
- Injection de variables dynamiques (`{{variable}}`) ;
- Mention obligatoire de responsabilite de l'avocat avant tout export.
"""
import re

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from communs.constantes import PALIER_3
from comptes.models import Avocat
from dossiers.models import Acte
from journal.models import JournalHorodate

MENTION_RESPONSABILITE_AVOCAT_H7 = (
    "L'avocat demeure seul auteur, verificateur et responsable de "
    "l'acte et des clauses utilisees apres relecture avant tout export."
)

_PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


def _verifier_avocat_palier_3(avocat):
    """Verifie que l'avocat existe et appartient au palier 3."""
    from django.conf import settings

    if getattr(settings, "MIZANE_ACCES_OUVERT", False) and isinstance(avocat, Avocat):
        return
    if (
        avocat is None
        or not isinstance(avocat, Avocat)
        or getattr(avocat, "palier", None) != PALIER_3
    ):
        raise PermissionDenied(
            "La bibliotheque privee du cabinet est reservee aux avocats de palier 3."
        )


def _rendre_template_variables(texte_modele, variables):
    """Remplace les motifs `{{variable}}` et retourne `(texte_rendu, manquantes)`."""
    texte = str(texte_modele or "")
    vars_dict = dict(variables or {})
    manquantes = []

    def _remplacer(match):
        cle = match.group(1)
        if cle not in vars_dict or vars_dict[cle] in (None, ""):
            if cle not in manquantes:
                manquantes.append(cle)
            return match.group(0)
        return str(vars_dict[cle])

    rendu = _PLACEHOLDER_RE.sub(_remplacer, texte)
    return rendu, manquantes


@transaction.atomic
def enregistrer_variante_privee_h7(
    avocat,
    modele_bo,
    titre_variante,
    contenu_clause,
    dossier=None,
    format_fichier=Acte.FORMAT_DOCX,
):
    """Enregistre une variante privee de modele/clause rattachee a un
    modele verifie au BO pour un avocat de palier 3.
    """
    _verifier_avocat_palier_3(avocat)

    titre = str(titre_variante or "").strip()
    contenu = str(contenu_clause or "").strip()
    if not titre or not contenu:
        raise ValidationError(
            "Le titre de la variante et le contenu de la clause sont obligatoires."
        )
    if modele_bo is None:
        raise ValidationError(
            "Un modele verifie au BO est requis pour creer une variante privee."
        )

    donnees_bibliotheque = {
        "bibliotheque_privee_h7": True,
        "variante_titre": titre,
        "contenu_clause": contenu,
        "modele_bo_id": getattr(modele_bo, "pk", modele_bo),
    }

    acte = Acte.objects.create(
        avocat=avocat,
        modele=modele_bo,
        dossier=dossier,
        donnees_injectees=donnees_bibliotheque,
        format_fichier=format_fichier,
        mention_affichee=False,
    )

    return {
        "acte_id": acte.pk,
        "avocat_id": avocat.pk,
        "variante_titre": titre,
        "contenu_clause": contenu,
        "mention_obligatoire": MENTION_RESPONSABILITE_AVOCAT_H7,
        "mention_affichee": acte.mention_affichee,
        "acte": acte,
    }


@transaction.atomic
def exporter_variante_privee_h7(
    acte,
    avocat,
    variables_dynamiques=None,
    mention_responsabilite_acceptee=False,
):
    """Injecte les variables dynamiques dans la variante privee et prepare
    l'export uniquement si la mention de responsabilite est acceptee.
    """
    _verifier_avocat_palier_3(avocat)

    if not isinstance(acte, Acte) or acte.avocat_id != avocat.pk:
        raise PermissionDenied(
            "Cet acte n'appartient pas a la bibliotheque de cet avocat."
        )

    if not mention_responsabilite_acceptee:
        raise ValidationError(
            "La mention obligatoire de responsabilite de l'avocat doit "
            "etre affichee et acceptee avant tout export."
        )

    donnees = dict(acte.donnees_injectees or {})
    contenu_source = str(donnees.get("contenu_clause") or "")
    texte_rendu, variables_manquantes = _rendre_template_variables(
        contenu_source, variables_dynamiques
    )
    if variables_manquantes:
        raise ValidationError(
            f"Variables dynamiques manquantes : {', '.join(variables_manquantes)}"
        )

    donnees["variables_dynamiques"] = dict(variables_dynamiques or {})
    donnees["texte_rendu_export"] = texte_rendu
    donnees["mention_responsabilite"] = MENTION_RESPONSABILITE_AVOCAT_H7

    acte.donnees_injectees = donnees
    acte.mention_affichee = True
    acte.save(update_fields=["donnees_injectees", "mention_affichee", "modifie_le"])

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_EXPORT_ACTE_PRIVE_H7,
        acteur=avocat.utilisateur,
        dossier=acte.dossier,
        details={
            "acte_id": acte.pk,
            "avocat_id": avocat.pk,
            "palier": avocat.palier,
            "mention_affichee": True,
            "mention_responsabilite": MENTION_RESPONSABILITE_AVOCAT_H7,
        },
    )

    return {
        "acte_id": acte.pk,
        "format_fichier": acte.format_fichier,
        "texte_rendu": texte_rendu,
        "mention_obligatoire": MENTION_RESPONSABILITE_AVOCAT_H7,
        "mention_affichee": acte.mention_affichee,
        "pret_pour_export": True,
    }
