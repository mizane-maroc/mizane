"""Synthese vocale (TTS) pour la lecture des reponses en darija (F2).

Fournisseur choisi par Moulay le 18 novembre 2026 : Azure AI
Speech. Voix par defaut : Jamal (``ar-MA-JamalNeural``,
masculin, locale ``ar-MA``), voix en option : Mouna
(``ar-MA-MounaNeural``, feminin). Les deux noms ont le chiffre
1 en numerologie pythagoricienne (leadership, premier,
pionnier). Le fournisseur est BRANCHE depuis le 18 novembre
2026 (decision 18) : la synthese passe par l'API REST Azure AI
Speech (region France Central, palier F0), via le connecteur
``custom.azure-ai-speech``. La cle API vit dans le Secure
Vault, jamais dans le code ni dans une variable
d'environnement : le programme auxiliaire
``custom.azure-ai-speech/bin/synthetiser.py`` demande un
substitut a ``dynamic_credentials.py``, qui le place dans
l'en-tete ``Ocp-Apim-Subscription-Key``.

Avant ce choix, la voix des echantillons audio etait Helio
(variante A, ecriture arabe), apres un test d'ecoute de trois
variantes (rapport ``~/workspace/mizane/test-tts-darija-
rapport.md``) : les variantes B (romanise) et C (voix Aria)
sont ecartees. Helio etait la voix de l'outil d'echantillon,
pas une voix Azure : elle est remplacee par Jamal pour la
plateforme.

Ce module ne contient AUCUNE cle : la synthese reelle passe
par le programme auxiliaire du connecteur
``custom.azure-ai-speech`` (voir ``voix/README.md``), qui
obtient un substitut d'identifiant aupres du Secure Vault. Un
texte vide est refuse, une voix inconnue est refusee, et un
echec de synthese leve une erreur claire au lieu d'etre
simule.

Regle de choix du texte a lire, pour chaque point de la reponse :
pour le point 1, d'abord la traduction darija en ecriture arabe
du modele separe ``voix.TraductionDarija`` si elle existe et est
disponible, sinon texte darija en ecriture arabe s'il existe dans
le corpus, sinon texte arabe standard s'il existe, sinon rien
(le point est alors signale comme non pret, avec un message
clair). Pour les points 2 a 8, d'abord la traduction darija du
champ ``points_darija`` du meme modele separe (validee par
Moulay le 18 novembre 2026), sinon la regle du corpus sans
changement. Le point 8 (libelles et liens) a une traduction
mais pas de texte vocal : ses passages sont vides. Aucun texte
n'est invente ni traduit ici : tout vient du corpus ou des
traductions validees par Moulay le 18 novembre 2026. Les
traductions vivent dans un modele separe parce que l'importeur
du corpus ecrase ``QuestionVerifiee.points`` a chaque reimport
(voir ``voix/models.py``).
"""
from abc import ABC, abstractmethod
from pathlib import Path
import subprocess
import sys

from django.conf import settings

# Fournisseur et voix de lecture darija, choisis par Moulay le
# 18 novembre 2026 ("Ka nekhtar Jamal"). Fournisseur : Azure AI
# Speech. Voix par defaut : Jamal (masculin, locale ar-MA) ;
# voix en option : Mouna (feminin, meme locale). Les voix Azure
# n'ont pas de variante : VARIANTE_DARIJA_DEFAUT vaut None.
FOURNISSEUR_AZURE = "azure"
LOCALE_DARIJA_DEFAUT = "ar-MA"
VOIX_JAMAL = "ar-MA-JamalNeural"
VOIX_MOUNA = "ar-MA-MounaNeural"
VOIX_DARIJA_DEFAUT = VOIX_JAMAL
VOIX_DARIJA_ALTERNATIVE = VOIX_MOUNA
VOIX_DARIJA_CONNUES = (VOIX_JAMAL, VOIX_MOUNA)
VOIX_DARIJA_NOMS = {VOIX_JAMAL: "Jamal", VOIX_MOUNA: "Mouna"}
VOIX_DARIJA_NOMS_COURTS = {"jamal": VOIX_JAMAL, "mouna": VOIX_MOUNA}
VARIANTE_DARIJA_DEFAUT = None
LANGUE_SYNTHESE_DARIJA_DEFAUT = "ar"
DATE_CHOIX_VOIX = "2026-11-18"

# Reglages lus dans settings, avec repli sur les valeurs ci-dessus.
# Aucun de ces reglages ne contient de secret : la cle Azure vit
# dans la connexion ``custom.azure-ai-speech`` (Secure Vault),
# jamais dans le code ni dans une variable d'environnement.
REGLAGE_FOURNISSEUR = "MIZANE_TTS_FOURNISSEUR"
REGLAGE_VOIX_DARIJA = "MIZANE_TTS_VOIX_DARIJA"
REGLAGE_VARIANTE_DARIJA = "MIZANE_TTS_VARIANTE_DARIJA"
REGLAGE_LANGUE_DARIJA = "MIZANE_TTS_LANGUE_DARIJA"
FOURNISSEUR_NON_BRANCHE = "non_branche"

# Branchement Azure : connexion enregistree, region, format de
# sortie et programme auxiliaire du connecteur. Le programme
# auxiliaire recoit le texte par l'entree standard (jamais en
# argument de commande) et renvoie les octets MP3 sur la sortie
# standard. Point de terminaison TTS documente par Microsoft
# pour France Central :
# francecentral.tts.speech.microsoft.com/cognitiveservices/v1.
CONNEXION_AZURE = "custom.azure-ai-speech"
AZURE_REGION = "francecentral"
AZURE_HOTE_TTS = "francecentral.tts.speech.microsoft.com"
AZURE_FORMAT_SORTIE = "audio-16khz-128kbitrate-mono-mp3"
CHEMIN_HELPER_AZURE = (
    Path.home()
    / "workspace"
    / "custom-connectors"
    / "custom.azure-ai-speech"
    / "bin"
    / "synthetiser.py"
)


def _nettoyer_message(message):
    """Retire tout substitut d'identifiant (``hsurr:...``) d'un
    message avant de l'afficher ou de le journaliser. La vraie
    cle ne passe jamais par ici, mais un substitut ne doit pas
    fuiter non plus."""
    texte = str(message)
    while "hsurr:" in texte:
        debut = texte.index("hsurr:")
        fin = debut + 6
        while fin < len(texte) and not texte[fin].isspace():
            fin += 1
        texte = texte[:debut] + "[identifiant]" + texte[fin:]
    return texte


def _identifiant_azure_disponible():
    """Vrai si un identifiant Azure peut etre obtenu aupres du
    Secure Vault (connexion ``custom.azure-ai-speech``
    joignable). Cela prouve seulement que la connexion existe :
    seule une synthese reussie prouve que la cle est valide.
    Ne leve jamais, pour que l'indisponibilite reste un etat
    declare, pas un plantage."""
    chemin = "/opt/muse/skills/custom-connector-setup/bin"
    if chemin not in sys.path:
        sys.path.insert(0, chemin)
    try:
        from dynamic_credentials import dynamic_credential_entry

        entree = dynamic_credential_entry(CONNEXION_AZURE)
        return bool(
            str(entree.get("surrogate", "")).startswith("hsurr:")
        )
    except Exception:
        return False


def _reglage(nom, defaut):
    """Valeur d'un reglage TTS, ou le defaut si absent."""
    return getattr(settings, nom, defaut)


def resoudre_voix(demandee=None):
    """Identifiant de voix Azure correspondant a une demande.

    Sans demande (None ou chaine vide) : la voix par defaut,
    Jamal. Accepte le nom court (``jamal``, ``mouna``,
    insensible a la casse) ou l'identifiant complet
    (``ar-MA-JamalNeural``, ``ar-MA-MounaNeural``). Toute autre
    valeur leve ValueError avec un message clair qui liste les
    voix disponibles : jamais de voix inventee, jamais de repli
    silencieux sur une autre voix."""
    if demandee is None:
        return VOIX_DARIJA_DEFAUT
    texte = str(demandee).strip()
    if not texte:
        return VOIX_DARIJA_DEFAUT
    cle = texte.lower()
    if cle in VOIX_DARIJA_NOMS_COURTS:
        return VOIX_DARIJA_NOMS_COURTS[cle]
    for voix in VOIX_DARIJA_CONNUES:
        if cle == voix.lower():
            return voix
    raise ValueError(
        "Voix inconnue : "
        + texte
        + ". Voix disponibles : Jamal (ar-MA-JamalNeural, voix "
        "par defaut) et Mouna (ar-MA-MounaNeural, en option)."
    )


def voix_disponibles():
    """Liste des voix Azure configurables, dans l'ordre :
    Jamal (par defaut), puis Mouna (en option)."""
    return [
        {"id": VOIX_JAMAL, "nom": "Jamal", "defaut": True},
        {"id": VOIX_MOUNA, "nom": "Mouna", "defaut": False},
    ]


def _contient_ecriture_arabe(texte):
    """Vrai si le texte contient au moins un signe de l'ecriture
    arabe (plages Unicode arabe et formes de presentation). Un
    texte darija romanise (alphabet latin) renvoie Faux."""
    if not texte:
        return False
    for signe in str(texte):
        if (
            "\u0600" <= signe <= "\u06ff"
            or "\u0750" <= signe <= "\u077f"
            or "\ufb50" <= signe <= "\ufeff"
        ):
            return True
    return False


class FournisseurTTSIndisponible(Exception):
    """Levee quand la synthese est demandee alors que le
    fournisseur n'est pas branche ou ne peut pas repondre."""


class FournisseurTTS(ABC):
    """Interface que tout fournisseur de synthese vocale doit
    respecter.

    Une classe concrete implemente ``disponible()`` et
    ``synthetiser()``. ``preparer()`` ne fait aucun appel reseau :
    elle construit seulement la demande de synthese (texte, voix,
    langue, variante) que le fournisseur reel consommera. La voix,
    la langue et la variante viennent des reglages, jamais d'une
    valeur codee en dur dans la classe concrete.
    """

    nom = "inconnu"

    def __init__(self, voix_id=None, langue=None, variante=None):
        # La voix est validee par resoudre_voix : une voix
        # inconnue (par exemple l'ancienne voix Helio, qui n'est
        # pas une voix Azure) leve ValueError avec un message
        # clair, au lieu d'etre utilisee en silence. Un nom court
        # ("mouna") est resolu vers son identifiant complet.
        self.voix_id = resoudre_voix(
            voix_id
            if voix_id
            else _reglage(REGLAGE_VOIX_DARIJA, VOIX_DARIJA_DEFAUT)
        )
        self.langue = langue or _reglage(
            REGLAGE_LANGUE_DARIJA, LANGUE_SYNTHESE_DARIJA_DEFAUT
        )
        self.variante = variante or _reglage(
            REGLAGE_VARIANTE_DARIJA, VARIANTE_DARIJA_DEFAUT
        )

    @abstractmethod
    def disponible(self):
        """Vrai si le fournisseur peut synthetiser maintenant."""

    def preparer(self, texte_arabe):
        """Construit la demande de synthese pour un texte en
        ecriture arabe. Leve ValueError si le texte est vide, et
        FournisseurTTSIndisponible si le fournisseur ne peut pas
        repondre. Aucun appel reseau."""
        if not texte_arabe or not str(texte_arabe).strip():
            raise ValueError("Le texte a lire est vide.")
        if not self.disponible():
            raise FournisseurTTSIndisponible(
                "La lecture vocale n'est pas disponible pour "
                "l'instant : aucun fournisseur de synthese vocale "
                "n'est branche."
            )
        return {
            "texte": str(texte_arabe),
            "voix": self.voix_id,
            "langue": self.langue,
            "variante": self.variante,
            "fournisseur": self.nom,
        }

    def synthetiser(self, texte_arabe):
        """Synthetise le texte et renvoie l'audio (octets) ou
        l'adresse de l'audio, selon le fournisseur. La classe de
        base ne sait pas le faire : c'est la classe concrete du
        fournisseur reel qui l'implemente."""
        raise NotImplementedError(
            "Aucun fournisseur de synthese vocale n'est branche."
        )


class FournisseurTTSNonBranche(FournisseurTTS):
    """Fournisseur par defaut : aucun fournisseur reel n'est
    branche. Toute demande de synthese est refusee avec un
    message clair, au lieu d'etre simulee."""

    nom = FOURNISSEUR_NON_BRANCHE

    def disponible(self):
        return False

    def synthetiser(self, texte_arabe):
        raise FournisseurTTSIndisponible(
            "La lecture vocale n'est pas disponible pour "
            "l'instant : aucun fournisseur de synthese vocale "
            "n'est branche. Le texte a lire reste affiche a "
            "l'ecran."
        )


class FournisseurTTSAzure(FournisseurTTS):
    """Fournisseur Azure AI Speech, choisi par Moulay le 18
    novembre 2026 (voix Jamal par defaut, Mouna en option,
    locale ar-MA).

    BRANCHE depuis le 18 novembre 2026 (decision 18) :
    ``disponible()`` est vrai quand un identifiant peut etre
    obtenu aupres du Secure Vault (connexion
    ``custom.azure-ai-speech``), ``synthetiser()`` appelle
    l'API REST Azure (region France Central, palier F0) par le
    programme auxiliaire du connecteur, qui porte la cle. La
    cle ne passe jamais par ce module : ni en argument, ni en
    variable d'environnement, ni dans un journal. Un echec
    leve ``FournisseurTTSIndisponible`` avec un message clair,
    jamais de voix inventee, jamais de repli silencieux."""

    nom = FOURNISSEUR_AZURE

    def disponible(self):
        return _identifiant_azure_disponible()

    def synthetiser(self, texte_arabe):
        if not texte_arabe or not str(texte_arabe).strip():
            raise ValueError("Le texte a lire est vide.")
        if not self.disponible():
            raise FournisseurTTSIndisponible(
                "La lecture vocale n'est pas disponible pour "
                "l'instant : l'identifiant Azure AI Speech est "
                "indisponible (connexion custom.azure-ai-speech "
                "injoignable). Le texte a lire reste affiche a "
                "l'ecran."
            )
        if not CHEMIN_HELPER_AZURE.exists():
            raise FournisseurTTSIndisponible(
                "La lecture vocale n'est pas disponible pour "
                "l'instant : le programme de synthese Azure est "
                "introuvable ("
                + str(CHEMIN_HELPER_AZURE)
                + "). Le texte a lire reste affiche a l'ecran."
            )
        try:
            resultat = subprocess.run(
                [
                    sys.executable,
                    str(CHEMIN_HELPER_AZURE),
                    "--voix",
                    self.voix_id,
                    "--format",
                    AZURE_FORMAT_SORTIE,
                ],
                input=str(texte_arabe).encode("utf-8"),
                capture_output=True,
                timeout=180,
            )
        except (OSError, subprocess.SubprocessError) as erreur:
            raise FournisseurTTSIndisponible(
                "La lecture vocale n'est pas disponible pour "
                "l'instant : l'appel au fournisseur Azure a "
                "echoue ("
                + _nettoyer_message(erreur)
                + "). Le texte a lire reste affiche a l'ecran."
            ) from erreur
        if resultat.returncode != 0:
            detail = _nettoyer_message(
                resultat.stderr.decode("utf-8", errors="replace")
            ).strip()[:500]
            raise FournisseurTTSIndisponible(
                "La synthese vocale Azure a echoue : "
                + detail
                + " Le texte a lire reste affiche a l'ecran."
            )
        audio = resultat.stdout
        if not audio:
            raise FournisseurTTSIndisponible(
                "La synthese vocale Azure a renvoye un audio "
                "vide. Le texte a lire reste affiche a l'ecran."
            )
        return audio


# Registre des fournisseurs connus, par nom de reglage. Un
# fournisseur reel s'ajoute ici (une ligne) et se choisit par le
# reglage MIZANE_TTS_FOURNISSEUR.
FOURNISSEURS_TTS = {
    FOURNISSEUR_NON_BRANCHE: FournisseurTTSNonBranche,
    FOURNISSEUR_AZURE: FournisseurTTSAzure,
}


def fournisseur_tts():
    """Fournisseur configure, ou le fournisseur Azure (non
    branche) par defaut, ou le fournisseur non branche si le
    nom configure est inconnu."""
    nom = _reglage(REGLAGE_FOURNISSEUR, FOURNISSEUR_AZURE)
    classe = FOURNISSEURS_TTS.get(nom, FournisseurTTSNonBranche)
    return classe()


def _traduction_darija_disponible(question):
    """Traduction darija du point 1, si elle existe, est marquee
    disponible et contient de l'ecriture arabe, sinon None. Une
    traduction marquee indisponible (par exemple quand le point 1
    ne donne aucune reponse de fond) n'est jamais servie."""
    from voix.models import TraductionDarija

    try:
        traduction = question.traduction_darija
    except TraductionDarija.DoesNotExist:
        return None
    if not traduction.disponible:
        return None
    texte = traduction.texte_darija
    if texte and _contient_ecriture_arabe(texte):
        return traduction
    return None


def _points_darija(question):
    """Traductions darija des points 2 a 8, si la ligne
    TraductionDarija existe, sinon []. Chaque element est un
    objet {point, darija, passages}. Le marqueur
    ``disponible`` ne s'applique qu'au point 1 : les points
    2 a 8 sont servis quand leur traduction existe et contient
    de l'ecriture arabe, independamment de ce marqueur."""
    from voix.models import TraductionDarija

    try:
        traduction = question.traduction_darija
    except TraductionDarija.DoesNotExist:
        return []
    return list(traduction.points_darija or [])


def _point_darija(question, numero):
    """Entree {point, darija, passages} du point demande dans
    ``points_darija``, ou None."""
    for entree in _points_darija(question):
        if int(entree.get("point", 0)) == int(numero):
            return entree
    return None


def texte_lecture_point(question, numero):
    """Texte d'un point, pret pour la synthese en darija, en
    ecriture arabe. Point 1 : d'abord la traduction darija du
    modele separe ``voix.TraductionDarija`` si elle existe et est
    disponible, sinon la regle du corpus (darija en ecriture
    arabe, puis arabe standard). Points 2 a 8 : d'abord la
    traduction darija du champ ``points_darija`` du meme modele
    separe si elle existe et contient de l'ecriture arabe, sinon
    la regle du corpus sans changement. Renvoie (texte, source)
    avec source dans {"dar", "ar", None}. Aucun texte n'est
    invente."""
    if int(numero) == 1:
        traduction = _traduction_darija_disponible(question)
        if traduction is not None:
            return traduction.texte_darija, "dar"
    else:
        entree = _point_darija(question, numero)
        if entree is not None:
            texte_dar = entree.get("darija") or ""
            if texte_dar and _contient_ecriture_arabe(texte_dar):
                return texte_dar, "dar"
    point = (question.points or {}).get(str(numero), {})
    if not isinstance(point, dict):
        return None, None
    texte_dar = point.get("dar")
    if texte_dar and _contient_ecriture_arabe(texte_dar):
        return texte_dar, "dar"
    texte_ar = point.get("ar")
    if texte_ar:
        return texte_ar, "ar"
    return None, None


def texte_lecture_intitule(question):
    """Intitule de la question, en ecriture arabe, avec la meme
    regle que les points : darija en ecriture arabe, sinon arabe
    standard, sinon None."""
    traductions = question.intitule_i18n or {}
    texte_dar = traductions.get("dar")
    if texte_dar and _contient_ecriture_arabe(texte_dar):
        return texte_dar, "dar"
    texte_ar = traductions.get("ar")
    if texte_ar:
        return texte_ar, "ar"
    return None, None


def passages_lecture_point(question, numero):
    """Passages vocaux d'un point, dans l'ordre. Point 1 : la
    liste ``passages`` de la traduction darija si elle existe et
    est disponible, sinon le texte seul si un texte existe, sinon
    []. Points 2 a 8 : la liste ``passages`` de l'entree
    correspondante de ``points_darija`` si elle existe (le point
    8 n'a pas de texte vocal : liste vide), sinon le texte seul
    si un texte existe, sinon []. La concatenation des passages,
    joints par un seul espace, reproduit le texte du point."""
    if int(numero) == 1:
        traduction = _traduction_darija_disponible(question)
        if traduction is not None and traduction.passages:
            return list(traduction.passages)
    else:
        entree = _point_darija(question, numero)
        if entree is not None:
            return list(entree.get("passages") or [])
    texte, _source = texte_lecture_point(question, numero)
    if texte:
        return [texte]
    return []


def preparer_lecture(question, voix_demandee=None):
    """Charge utile de l'endpoint de lecture pour une question
    verifiee du corpus. Renvoie le texte darija en ecriture arabe
    de chaque point quand il existe, la voix demandee (Jamal par
    defaut, Mouna en option, parametre ``voix_demandee`` : nom
    court ou identifiant complet ; une voix inconnue leve
    ValueError avec un message clair), et l'etat de
    disponibilite. La lecture vocale F2 lit le point 1,
    l'explication simple : la lecture est disponible quand le
    fournisseur est branche ET que le point 1 est pret
    (traduction darija en ecriture arabe disponible).
    ``texte_pret`` reste l'indicateur de completude des 8
    points, sa semantique ne change pas. Sinon, le message
    explique clairement ce qui manque. Le champ
    ``lecture_continue`` decrit la lecture par chapitres du
    point 1 : mode ``continue_automatique`` avec les chapitres
    dans l'ordre quand le point 1 est pret, mode
    ``indisponible`` sinon. Aucun appel reseau, aucune
    synthese ici."""
    fournisseur = fournisseur_tts()
    # Voix demandee : resolue avant tout le reste, pour qu'une
    # voix inconnue soit rejetee avec un message clair, meme
    # quand le fournisseur n'est pas branche.
    voix_id = resoudre_voix(voix_demandee)
    voix_nom = VOIX_DARIJA_NOMS[voix_id]
    voix_est_defaut = voix_id == VOIX_DARIJA_DEFAUT
    points = []
    for numero in range(1, 9):
        texte, source = texte_lecture_point(question, numero)
        points.append(
            {
                "numero": numero,
                "texte_arabe": texte,
                "source": source,
                "pret": texte is not None,
                "passages": passages_lecture_point(question, numero),
            }
        )
    texte_pret = all(point["pret"] for point in points)
    point1 = points[0]
    point1_pret = point1["pret"]
    point1_passages = point1["passages"]
    # Lecture continue (decision de Moulay le 18 novembre 2026,
    # apres l'etude Mayer, principe de segmentation) : quand le
    # point 1 est pret, les passages s'enchainent automatiquement
    # dans l'ordre, comme les chapitres d'un livre audio. Le
    # contrat expose les chapitres dans l'ordre, avec leur index
    # et leur longueur, pour que le frontal puisse jouer le
    # passage suivant a la fin du precedent, mettre en pause,
    # revenir a un chapitre precis et reecouter un seul passage.
    # Le mode ne depend que du contenu (point 1 pret), pas du
    # fournisseur : ``disponible`` reste l'indicateur qui exige
    # en plus un fournisseur branche.
    if point1_pret:
        lecture_continue = {
            "mode": "continue_automatique",
            "nombre_passages": len(point1_passages),
            "chapitres": [
                {
                    "index": index,
                    "longueur": len(passage),
                    "texte": passage,
                }
                for index, passage in enumerate(point1_passages)
            ],
        }
    else:
        lecture_continue = {
            "mode": "indisponible",
            "nombre_passages": 0,
            "chapitres": [],
        }
    intitule_arabe, source_intitule = texte_lecture_intitule(question)
    if not fournisseur.disponible():
        message = (
            "La lecture vocale n'est pas disponible pour "
            "l'instant : le fournisseur Azure AI Speech ne peut "
            "pas etre joint (identifiant indisponible). Le texte "
            "a lire reste affiche a l'ecran."
        )
    elif not point1_pret:
        precision_voix = (
            "voix par defaut" if voix_est_defaut else "en option"
        )
        message = (
            "La lecture vocale en darija n'est pas encore "
            "disponible pour cette question : la traduction "
            "darija en ecriture arabe n'a pas encore ete "
            "fournie. La voix choisie reste "
            + voix_nom
            + " ("
            + voix_id
            + ", "
            + precision_voix
            + ")."
        )
    else:
        message = ""
    return {
        "question_id": question.id,
        "domaine": question.domaine.slug,
        "numero": question.numero,
        "intitule": question.intitule,
        "intitule_arabe": intitule_arabe,
        "intitule_source": source_intitule,
        "langue": "dar",
        "voix": {
            "id": voix_id,
            "nom": voix_nom,
            "defaut": voix_est_defaut,
            "locale": LOCALE_DARIJA_DEFAUT,
            "variante": fournisseur.variante,
            "langue_synthese": fournisseur.langue,
            "choisie_le": DATE_CHOIX_VOIX,
            "choisie_par": (
                "Moulay, choix du 18 novembre 2026 "
                "(\"Ka nekhtar Jamal\")"
            ),
            "voix_disponibles": voix_disponibles(),
        },
        "fournisseur": fournisseur.nom,
        "fournisseur_disponible": fournisseur.disponible(),
        "texte_pret": texte_pret,
        "point1_pret": point1_pret,
        "point1_passages": point1_passages,
        "lecture_continue": lecture_continue,
        "disponible": fournisseur.disponible() and point1_pret,
        "message": message,
        "points": points,
    }
