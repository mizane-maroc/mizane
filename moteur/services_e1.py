"""Arbre de qualification E1 (Lot E).

Arbre ferme en donnees pures (questions fermees, reponses orientees vers
des references (domaine_slug, numero) de QuestionVerifiee du corpus).
Aucune interpretation libre : si une reponse ne correspond a aucune
question existante en base ou qu'aucune branche ne correspond, le
service renvoie un signal de repli explicite vers la recherche F1
classique (moteur.services.repondre).
"""
from corpus.models import QuestionVerifiee
from moteur.services import MoteurReponses

ARBRE_QUALIFICATION_E1 = {
    "racine": {
        "id": "racine",
        "libelle_fr": "Quel est le domaine principal de votre situation ?",
        "libelle_dar": "شنو هو المجال الرئيسي ديال الوضعية ديالك؟",
        "options": {
            "travail": {
                "libelle_fr": "Travail / Licenciement",
                "libelle_dar": "الشغل / الطرد",
                "suivant": "travail_motif",
                "questions_cibles": [],
            },
            "famille": {
                "libelle_fr": "Famille / Etat civil",
                "libelle_dar": "الأسرة / الحالة المدنية",
                "suivant": "famille_acte",
                "questions_cibles": [],
            },
            "autre": {
                "libelle_fr": "Autre situation",
                "libelle_dar": "وضعية أخرى",
                "suivant": None,
                "questions_cibles": [],
            },
        },
    },
    "travail_motif": {
        "id": "travail_motif",
        "libelle_fr": "Votre contrat a-t-il ete rompu par l'employeur ?",
        "libelle_dar": "واش المشغل فسخ عقد الشغل ديالك؟",
        "options": {
            "oui": {
                "libelle_fr": "Oui",
                "libelle_dar": "نعم",
                "suivant": None,
                "questions_cibles": [("travail", 1)],
            },
            "non": {
                "libelle_fr": "Non",
                "libelle_dar": "لا",
                "suivant": None,
                "questions_cibles": [("travail", 2)],
            },
        },
    },
    "famille_acte": {
        "id": "famille_acte",
        "libelle_fr": "S'agit-il d'une procedure devant le tribunal ?",
        "libelle_dar": "واش هاد المسطرة قدام المحكمة؟",
        "options": {
            "oui": {
                "libelle_fr": "Oui",
                "libelle_dar": "نعم",
                "suivant": None,
                "questions_cibles": [("famille", 1)],
            },
            "non": {
                "libelle_fr": "Non",
                "libelle_dar": "لا",
                "suivant": None,
                "questions_cibles": [],
            },
        },
    },
}


def obtenir_noeud_e1(noeud_id="racine"):
    """Retourne la definition d'un noeud de l'arbre ferme, ou None."""
    return ARBRE_QUALIFICATION_E1.get(noeud_id)


def qualifier_par_arbre_e1(
    reponses,
    arbre=None,
    langue="fr",
    texte_repli="",
    utilisateur=None,
):
    arbre_actif = arbre if arbre is not None else ARBRE_QUALIFICATION_E1
    reponses = reponses or {}
    noeud_courant = arbre_actif.get("racine")
    cibles_retenues = []

    while noeud_courant is not None:
        noeud_id = noeud_courant["id"]
        if noeud_id not in reponses:
            return {
                "statut": "en_cours",
                "noeud_suivant": noeud_id,
                "questions": [],
                "repli_f1": False,
                "resultat_f1": None,
            }
        choix = reponses[noeud_id]
        option = noeud_courant.get("options", {}).get(choix)
        if option is None:
            cibles_retenues = []
            break
        cibles_retenues = list(option.get("questions_cibles", []))
        suivant_id = option.get("suivant")
        noeud_courant = arbre_actif.get(suivant_id) if suivant_id else None

    questions_trouvees = []
    for domaine_slug, numero in cibles_retenues:
        question = (
            QuestionVerifiee.objects.select_related("domaine")
            .filter(domaine__slug=domaine_slug, numero=numero)
            .first()
        )
        if question is not None:
            questions_trouvees.append(question)

    if questions_trouvees:
        return {
            "statut": "oriente",
            "noeud_suivant": None,
            "questions": questions_trouvees,
            "repli_f1": False,
            "resultat_f1": None,
        }

    resultat_f1 = None
    if texte_repli and str(texte_repli).strip():
        resultat_f1 = MoteurReponses().repondre(
            texte_repli,
            langue=langue,
            utilisateur=utilisateur,
        )

    return {
        "statut": "repli_f1",
        "noeud_suivant": None,
        "questions": [],
        "repli_f1": True,
        "resultat_f1": resultat_f1,
    }
