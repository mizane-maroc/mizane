"""Constantes des decisions figees de la communaute (points 15
et 16 de la section 8 du cahier des charges).

Decisions de Moulay du 20 novembre 2026, apres etude comparative
(Upwork Connects pour les credits, Canny / UserVoice et les
petitions du Parlement britannique pour les seuils de votes) :

- Bourse : publier une note coute 5 credits ; chaque palier
  recoit un quota mensuel inclus ; un pack de 50 credits a
  99 DH TTC permet de recharger ; repondre a une note est
  gratuit ; aucune mise en avant payante, jamais.
- Boite a Idees : a 15 votes, une idee passee en examen
  officiel avec reponse ; a 50 votes, elle devient prioritaire
  dans la file d'examen ; chaque compte dispose de 10 votes
  actifs au maximum pour garder la valeur du vote.
"""

# Bourse (point 15)
COUT_PUBLICATION_NOTE_BOURSE = 5
CREDITS_BOURSE_INCLUS_PAR_PALIER = {1: 10, 2: 30, 3: 100}
PACK_CREDITS_BOURSE_NOMBRE = 50
PACK_CREDITS_BOURSE_PRIX_DH_TTC = 99

# Boite a Idees (point 16)
SEUIL_EXAMEN_IDEE = 15
SEUIL_PRIORITE_IDEE = 50
VOTES_ACTIFS_MAX_PAR_COMPTE = 10
