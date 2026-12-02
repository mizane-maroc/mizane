"""Themes et blocs du parcours MRE.

Les blocs reprennent la structure du corpus du domaine MRE
(phase0-mre-corpus.md, lecture seulement) : 10 blocs, Q1 a Q110.
Les themes (documents, procuration, depot a distance) regroupent
des questions du corpus par numero ; le contenu de chaque question
est lu en base, jamais recopie ici.
"""

BLOCS_MRE = [
    ("A", "Statut et définition du MRE", 1, 10),
    ("B", "Services consulaires", 11, 22),
    ("C", "Droit de vote et participation politique", 23, 32),
    ("D", "Propriété immobilière au Maroc", 33, 44),
    ("E", "Famille et successions entre deux pays", 45, 56),
    ("F", "Argent, transferts et investissement", 57, 66),
    ("G", "Retour au Maroc", 67, 78),
    ("H", "Protection en cas de problème à l'étranger", 79, 88),
    ("I", "Nationalité et service militaire", 89, 98),
    ("J", "Fiscalité", 99, 110),
]

THEMES_MRE = [
    (
        "documents",
        "Documents",
        "Papiers et documents à préparer depuis l'étranger.",
        [2, 5, 6, 7, 12, 16, 17, 18],
    ),
    (
        "procuration",
        "Procuration",
        "Faire agir quelqu'un en ton nom au Maroc, depuis le "
        "consulat.",
        [13, 26, 34],
    ),
    (
        "depot-distance",
        "Dépôt à distance",
        "Régler une affaire au Maroc sans rentrer : immobilier, "
        "litige, divorce.",
        [33, 38, 44, 46, 47],
    ),
]

# Libelle exact, affiche sur chaque ecran du parcours MRE : Mizane
# ne depose rien pour l'utilisateur. Le depot sur Mahakim reste une
# action de l'avocat, avec ses propres identifiants.
LIBELLE_DEPOT = "Mizane ne dépose rien pour l'utilisateur."

# Entree des ecrans F3 (application parcours) : le parcours MRE
# reutilise ces ecrans par lien, sans dupliquer leur code. Les
# ecrans F3 sont construits par l'application parcours ; ces liens
# en sont le point d'entree convenu.
URL_PARCOURS_MRE = "/parcours/domaine/mre/"
URL_PARCOURS = "/parcours/"
