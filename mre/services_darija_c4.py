"""Service de completion et validation des traductions darija MRE (lot C, C4)."""

import re

CARACTERES_TIRET_INTERDITS = ("—", "–", "‒", "―")
CARACTERES_ARABES_RE = re.compile(r"[؀-ۿ]")


def verifier_zero_tiret(texte):
    """Verifie l'absence de tiret cadratin ou demi-cadratin dans le texte."""
    contenu = str(texte or "")
    for caractere in CARACTERES_TIRET_INTERDITS:
        if caractere in contenu:
            return False
    return True


def verifier_ecriture_arabe_conforme(texte):
    """Verifie que le texte contient des caracteres arabes et respecte zero tiret."""
    contenu = str(texte or "").strip()
    if not contenu:
        return False
    if not verifier_zero_tiret(contenu):
        return False
    return bool(CARACTERES_ARABES_RE.search(contenu))


def decouper_passages_courts(texte, taille_max=180):
    """Decoupe un texte en passages courts adaptes a la lecture continue."""
    contenu = re.sub(r"\s+", " ", str(texte or "")).strip()
    if not contenu:
        return []
    if not verifier_zero_tiret(contenu):
        raise ValueError("Tiret interdit detecte dans le texte darija.")

    morceaux = []
    separateurs = re.split(r"(?<=[.!?؟،؛])\s+", contenu)
    courant = ""

    for segment in separateurs:
        segment = segment.strip()
        if not segment:
            continue
        if len(segment) > taille_max:
            mots = segment.split(" ")
            for mot in mots:
                candidat = f"{courant} {mot}".strip() if courant else mot
                if len(candidat) <= taille_max:
                    courant = candidat
                else:
                    if courant:
                        morceaux.append(courant)
                    courant = mot
        else:
            candidat = f"{courant} {segment}".strip() if courant else segment
            if len(candidat) <= taille_max:
                courant = candidat
            else:
                if courant:
                    morceaux.append(courant)
                courant = segment

    if courant:
        morceaux.append(courant)

    return morceaux


def appliquer_traductions_darija_mre(questions_queryset, traductions_par_numero, taille_max=180):
    """Applique les traductions darija manquantes (jusqu'a 110/110) avec decoupage et lecture continue."""
    mises_a_jour = []
    for question in questions_queryset.order_by("numero"):
        numero = getattr(question, "numero", None)
        if numero not in traductions_par_numero:
            continue

        texte_dar = str(traductions_par_numero[numero] or "").strip()
        if not verifier_ecriture_arabe_conforme(texte_dar):
            raise ValueError(
                f"Traduction darija non conforme pour la question MRE n {numero}."
            )

        passages = decouper_passages_courts(texte_dar, taille_max=taille_max)
        i18n = dict(getattr(question, "intitule_i18n", None) or {})
        i18n["dar"] = texte_dar
        i18n["dar_passages"] = passages
        i18n["dar_lecture_continue"] = True

        points = dict(getattr(question, "points", None) or {})
        point_1 = dict(points.get("1") or {})
        point_1["dar"] = " ".join(passages)
        points["1"] = point_1

        question.intitule_i18n = i18n
        question.points = points
        question.save(update_fields=["intitule_i18n", "points"])
        mises_a_jour.append(question.id)

    return {
        "questions_mises_a_jour": len(mises_a_jour),
        "ids": mises_a_jour,
        "lecture_continue": True,
    }
