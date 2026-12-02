"""Calculateur successoral Moudawana (Lot 6, section 4.14.8).

Moteur deterministe de repartition successorale theorique.
Chaque resultat porte l'etiquette d'hypothese obligatoire.
Si le cas est complexe ou incomplet, ou si la repartition ne peut
pas sommer a 100 % avec les heritiers modelises (conjoint,
pere, mere, fils, filles), le service renvoie NECESSITE_AVOCAT :
la plateforme dit qu'elle ne sait pas plutot que d'inventer.

Regles appliquees :
- parts fixes (fard) : epouse 1/8 avec enfants sinon 1/4, pere
  1/6 avec enfants, mere 1/6 avec enfants sinon 1/3 ;
- reliquat (taasib) : aux enfants (un fils recoit le double
  d'une fille) s'il y en a, sinon au pere s'il est vivant ;
- si aucun heritier modelise ne peut prendre le reliquat, le cas
  va vers un avocat (le radd n'est pas implemente) ;
- si les parts fixes depassent 100 % (cas du 3awl), le cas va
  vers un avocat.
"""
from decimal import Decimal

ETIQUETTE_HYPOTHESE_SUCCESSION = (
    "Répartition théorique, calculée sur tes déclarations. "
    "Hadi des hypothèses, khasek tvalider hadchi m3a mohami (wla adoul) "
    "9bel ay démarche."
)


def _necessite_avocat(message):
    """Reponse standard : renvoi vers un avocat, avec l'etiquette."""
    return {
        "statut": "NECESSITE_AVOCAT",
        "message": message,
        "etiquette": ETIQUETTE_HYPOTHESE_SUCCESSION,
    }


def _valider_nombre(nombre, nom):
    """Valide un nombre d'enfants : entier non negatif, jamais
    un booleen. Renvoie (valeur, erreur)."""
    if isinstance(nombre, bool) or not isinstance(nombre, int):
        return None, "Le champ " + nom + " doit etre un nombre entier."
    if nombre < 0:
        return None, "Le champ " + nom + " ne peut pas etre negatif."
    return nombre, None


def calculer_succession_moudawana(
    epouse_survivante=False,
    pere_vivant=False,
    mere_vivante=False,
    nb_fils=0,
    nb_filles=0,
    cas_complexe_ou_incomplet=False,
):
    """Calcule la repartition theorique, ou renvoie vers un avocat."""
    nb_fils, erreur = _valider_nombre(nb_fils, "nb_fils")
    if erreur is not None:
        return {"statut": "ERREUR", "message": erreur}
    nb_filles, erreur = _valider_nombre(nb_filles, "nb_filles")
    if erreur is not None:
        return {"statut": "ERREUR", "message": erreur}

    if cas_complexe_ou_incomplet:
        return _necessite_avocat("Ce cas nécessite un avocat.")

    aucun_heritier = (
        not epouse_survivante
        and not pere_vivant
        and not mere_vivante
        and nb_fils == 0
        and nb_filles == 0
    )
    if aucun_heritier:
        return _necessite_avocat("Ce cas nécessite un avocat.")

    presence_enfants = nb_fils > 0 or nb_filles > 0
    parts_fixes = Decimal("0")
    detail_parts = []

    if epouse_survivante:
        part_epouse = (
            Decimal("1") / Decimal("8")
            if presence_enfants
            else Decimal("1") / Decimal("4")
        )
        parts_fixes += part_epouse
        detail_parts.append(
            {
                "heritier": "Épouse",
                "fraction": "1/8" if presence_enfants else "1/4",
                "pourcentage": round(float(part_epouse * 100), 2),
            }
        )
    if pere_vivant and presence_enfants:
        part_pere = Decimal("1") / Decimal("6")
        parts_fixes += part_pere
        detail_parts.append(
            {
                "heritier": "Père",
                "fraction": "1/6",
                "pourcentage": round(float(part_pere * 100), 2),
            }
        )
    if mere_vivante:
        part_mere = (
            Decimal("1") / Decimal("6")
            if presence_enfants
            else Decimal("1") / Decimal("3")
        )
        parts_fixes += part_mere
        detail_parts.append(
            {
                "heritier": "Mère",
                "fraction": "1/6" if presence_enfants else "1/3",
                "pourcentage": round(float(part_mere * 100), 2),
            }
        )

    if parts_fixes > Decimal("1"):
        return _necessite_avocat(
            "Ce cas nécessite un avocat (réduction proportionnelle "
            "des parts / l 3awl)."
        )

    reste_taasib = Decimal("1") - parts_fixes
    if reste_taasib > Decimal("0"):
        if presence_enfants:
            total_portions = Decimal(nb_fils * 2 + nb_filles)
            valeur_une_portion = reste_taasib / total_portions
            if nb_fils > 0:
                part_fils_total = valeur_une_portion * Decimal("2") * nb_fils
                detail_parts.append(
                    {
                        "heritier": "Fils (x" + str(nb_fils) + ")",
                        "nombre": nb_fils,
                        "pourcentage": round(
                            float(part_fils_total * 100), 2
                        ),
                        "pourcentage_individuel": round(
                            float(valeur_une_portion * 2 * 100), 2
                        ),
                    }
                )
            if nb_filles > 0:
                part_filles_total = valeur_une_portion * nb_filles
                detail_parts.append(
                    {
                        "heritier": "Filles (x" + str(nb_filles) + ")",
                        "nombre": nb_filles,
                        "pourcentage": round(
                            float(part_filles_total * 100), 2
                        ),
                        "pourcentage_individuel": round(
                            float(valeur_une_portion * 100), 2
                        ),
                    }
                )
        elif pere_vivant:
            detail_parts.append(
                {
                    "heritier": "Père",
                    "fraction": "reste (taasib)",
                    "pourcentage": round(float(reste_taasib * 100), 2),
                }
            )
        else:
            return _necessite_avocat(
                "Ce cas nécessite un avocat (aucun héritier modélisé "
                "ne peut prendre le reliquat)."
            )

    return {
        "statut": "HYPOTHESE_CALCULEE",
        "repartition": detail_parts,
        "etiquette": ETIQUETTE_HYPOTHESE_SUCCESSION,
    }
