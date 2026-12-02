"""Service deterministe de Fenetre de sejour au Maroc liee aux alertes F4 (lot D, D3)."""

from datetime import date, timedelta
import re

from django.utils import timezone

from corpus.models import QuestionVerifiee

LIBELLE_PAS_DE_VOYAGE_NI_RDV_D3 = (
    "Mizane n'organise ni voyage ni rendez-vous."
)

MENTION_DELAI_ABSENT_CORPUS = (
    "Delai absent du corpus : aucun calcul automatique de date limite n'est invente."
)

DELAIS_JOURS_RE = re.compile(
    r"(?<!\d)(\d{1,3})\s*(?:jours?|jour)\b",
    re.IGNORECASE,
)


def _normaliser_date_iso(valeur):
    """Convertit une date ou chaine ISO AAAA-MM-JJ en objet date, ou None."""
    if valeur is None:
        return None
    if isinstance(valeur, date):
        return valeur
    texte = str(valeur).strip()
    if not texte:
        return None
    return date.fromisoformat(texte)


def extraire_delais_depuis_corpus(questions=None, domaine_slug="mre"):
    """Extrait uniquement les delais (en jours) explicitement presents dans le corpus.

    N'invente aucun delai : si aucun delai n'est trouve dans les questions du corpus,
    renvoie une liste vide.
    """
    if questions is None:
        qs = QuestionVerifiee.objects.filter(domaine__slug=domaine_slug).order_by("numero")
    else:
        qs = questions

    delais_trouves = []
    vus = set()

    for question in qs:
        textes = [str(getattr(question, "intitule", "") or "")]
        points = getattr(question, "points", None)
        if isinstance(points, dict):
            for val in points.values():
                if isinstance(val, dict):
                    for txt in val.values():
                        if txt:
                            textes.append(str(txt))
                elif val:
                    textes.append(str(val))

        for bloc_texte in textes:
            for match in DELAIS_JOURS_RE.finditer(bloc_texte):
                jours = int(match.group(1))
                if jours > 0:
                    cle = (getattr(question, "id", None), jours)
                    if cle not in vus:
                        vus.add(cle)
                        delais_trouves.append(
                            {
                                "question_id": getattr(question, "id", None),
                                "numero_question": getattr(question, "numero", None),
                                "jours": jours,
                            }
                        )

    return delais_trouves


def analyser_fenetre_sejour_f4(
    date_arrivee,
    date_depart,
    alertes_f4=None,
    questions_corpus=None,
    date_reference=None,
):
    """Analyse la fenetre de sejour au Maroc face aux alertes F4 et aux delais du corpus.

    Calcule sur timezone.localdate() (ou date_reference fournie pour test).
    N'invente aucun delai absent du corpus.
    """
    arrivee = _normaliser_date_iso(date_arrivee)
    depart = _normaliser_date_iso(date_depart)
    if arrivee is None or depart is None:
        raise ValueError("Les dates d'arrivee et de depart au Maroc sont obligatoires.")
    if depart < arrivee:
        raise ValueError("La date de depart ne peut pas etre anterieure a la date d'arrivee.")

    aujourd_hui = date_reference or timezone.localdate()
    duree_sejour_jours = (depart - arrivee).days + 1
    sejour_actif_a_la_date = arrivee <= aujourd_hui <= depart

    delais_corpus = extraire_delais_depuis_corpus(questions=questions_corpus)
    delais_par_question = {}
    for item in delais_corpus:
        qid = item.get("question_id")
        if qid is not None:
            courant = delais_par_question.get(qid)
            if courant is None or item["jours"] < courant:
                delais_par_question[qid] = item["jours"]

    alertes_traitees = []
    for alerte in alertes_f4 or []:
        if not isinstance(alerte, dict):
            continue
        code = str(alerte.get("code") or alerte.get("titre") or "alerte_f4").strip()
        echeance = _normaliser_date_iso(alerte.get("date_echeance"))
        jours_fournis = alerte.get("delai_jours")
        question_id = alerte.get("question_id")

        if echeance is not None:
            couverture = arrivee <= echeance <= depart
            jours_restants = (echeance - aujourd_hui).days
            alertes_traitees.append(
                {
                    "code": code,
                    "question_id": question_id,
                    "date_echeance": echeance.isoformat(),
                    "delai_jours": int(jours_fournis) if jours_fournis is not None else None,
                    "delai_source_corpus": jours_fournis is not None,
                    "couverture_fenetre_sejour": couverture,
                    "jours_restants_depuis_reference": jours_restants,
                    "mention_delai": None,
                }
            )
        elif jours_fournis is not None and isinstance(jours_fournis, int) and jours_fournis > 0:
            date_limite = aujourd_hui + timedelta(days=jours_fournis)
            couverture = arrivee <= date_limite <= depart
            alertes_traitees.append(
                {
                    "code": code,
                    "question_id": question_id,
                    "date_echeance": date_limite.isoformat(),
                    "delai_jours": jours_fournis,
                    "delai_source_corpus": True,
                    "couverture_fenetre_sejour": couverture,
                    "jours_restants_depuis_reference": jours_fournis,
                    "mention_delai": None,
                }
            )
        elif question_id is not None and question_id in delais_par_question:
            delai_question = delais_par_question[question_id]
            date_limite = aujourd_hui + timedelta(days=delai_question)
            couverture = arrivee <= date_limite <= depart
            alertes_traitees.append(
                {
                    "code": code,
                    "question_id": question_id,
                    "date_echeance": date_limite.isoformat(),
                    "delai_jours": delai_question,
                    "delai_source_corpus": True,
                    "couverture_fenetre_sejour": couverture,
                    "jours_restants_depuis_reference": delai_question,
                    "mention_delai": None,
                }
            )
        else:
            alertes_traitees.append(
                {
                    "code": code,
                    "question_id": question_id,
                    "date_echeance": None,
                    "delai_jours": None,
                    "delai_source_corpus": False,
                    "couverture_fenetre_sejour": False,
                    "jours_restants_depuis_reference": None,
                    "mention_delai": MENTION_DELAI_ABSENT_CORPUS,
                }
            )

    return {
        "date_reference": aujourd_hui.isoformat(),
        "fenetre_sejour": {
            "date_arrivee": arrivee.isoformat(),
            "date_depart": depart.isoformat(),
            "duree_jours": duree_sejour_jours,
            "sejour_en_cours": sejour_actif_a_la_date,
        },
        "delais_corpus": delais_corpus,
        "alertes_f4": alertes_traitees,
        "organise_voyage_ou_rdv": False,
        "mention_obligatoire": LIBELLE_PAS_DE_VOYAGE_NI_RDV_D3,
    }
