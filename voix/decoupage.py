"""Decoupage d'un texte darija en passages vocaux.

Un texte long est difficile a ecouter d'une traite : il est
decoupe en plusieurs passages, aux frontieres de phrases, sans
rien enlever. La concatenation des passages, joints par un seul
espace, reproduit le texte d'origine (normalisation des espaces
blancs admise). Une phrase seule plus longue que le maximum reste
entiere : on ne coupe jamais une phrase en deux.
"""
import re

# Ponctuation de fin de phrase, suivie d'un espace : la decoupe
# se fait juste apres. Le point de suspension compte aussi.
_FIN_PHRASE = re.compile(r"([.!؟…])\s+")

# Longueur maximale d'un passage, en caracteres.
LONGUEUR_MAX_PASSAGE = 800


def decouper_passages(texte, longueur_max=LONGUEUR_MAX_PASSAGE):
    """Decoupe ``texte`` en passages de ``longueur_max`` caracteres
    au plus, aux frontieres de phrases, dans l'ordre. Les phrases
    sont accumulees jusqu'au maximum ; une phrase seule plus
    longue que le maximum reste entiere. Renvoie une liste de
    chaines non vides. Un texte vide ou blanc renvoie []."""
    if not texte or not str(texte).strip():
        return []
    texte = " ".join(str(texte).split())
    phrases = []
    position = 0
    for correspondance in _FIN_PHRASE.finditer(texte):
        fin = correspondance.end(1)
        phrases.append(texte[position:fin])
        position = correspondance.end()
    if position < len(texte):
        phrases.append(texte[position:])
    passages = []
    courant = ""
    for phrase in phrases:
        phrase = phrase.strip()
        if not phrase:
            continue
        if not courant:
            courant = phrase
        elif len(courant) + 1 + len(phrase) <= longueur_max:
            courant = courant + " " + phrase
        else:
            passages.append(courant)
            courant = phrase
    if courant:
        passages.append(courant)
    return passages
