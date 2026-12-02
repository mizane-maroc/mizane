"""Services de l'application recherche (Lot 2, F1).

Domaines proches : quand le moteur répond je ne sais pas, la page
propose les domaines dont le nom partage des mots avec la question.
La similarité est une proportion simple et déterministe (mots de la
question trouvés dans le nom du domaine, sans les mots vides),
triée par score décroissant puis par slug. Aucun domaine n'est
inventé : seuls les domaines du corpus sont proposés, et seulement
quand au moins un mot utile est partagé.
"""
from corpus.models import Domaine, QuestionVerifiee
from moteur.services import MoteurReponses

LIMITE_DOMAINES_PROCHES = 5


def domaines_proches(texte_normalise, limite=LIMITE_DOMAINES_PROCHES):
    """Domaines proches d'une question normalisée, par similarité
    de mots avec les noms de domaines (nom français, noms traduits
    quand ils existent, et slug). Renvoie une liste de dictionnaires
    {slug, nom, score}, triée par score décroissant puis slug. Une
    question sans jeton utile, ou sans aucun mot partagé avec un nom
    de domaine, donne une liste vide : aucun domaine n'est proposé
    au hasard."""
    jetons = MoteurReponses.jetons_utiles(texte_normalise)
    if not jetons:
        return []
    ensemble = set(jetons)
    notes = []
    for domaine in Domaine.objects.all():
        noms = [domaine.nom]
        noms.extend((domaine.nom_i18n or {}).values())
        noms.append(domaine.slug)
        mots = set()
        for nom in noms:
            if nom:
                mots.update(
                    MoteurReponses.jetons_utiles(
                        MoteurReponses.normaliser(nom)
                    )
                )
        trouves = len(ensemble & mots)
        if trouves:
            notes.append(
                (
                    domaine,
                    round(trouves / len(ensemble), 4),
                )
            )
    moteur = MoteurReponses()
    resultats = moteur.rechercher(texte_normalise, langue="fr", limite=20)
    meilleurs = {domaine: score for domaine, score in notes}
    for question, score in resultats:
        if score <= 0:
            continue
        domaine = question.domaine
        meilleurs[domaine] = max(meilleurs.get(domaine, 0.0), score)
    notes = [(domaine, round(score, 4)) for domaine, score in meilleurs.items()]
    notes.sort(key=lambda couple: (-couple[1], couple[0].slug))
    return [
        {
            "slug": domaine.slug,
            "nom": domaine.nom,
            "score": score,
        }
        for domaine, score in notes[:limite]
    ]
