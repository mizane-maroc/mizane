"""Veille du Bulletin officiel (lot 5, section 4.12) : brouillon
avec diff article par article, publication bloquee sans validation
humaine explicite et sans avis ecrit de l'avocat, archivage de
l'ancienne version.

Adaptation a nos modeles : notre ArticleBO porte une contrainte
d'unicite (loi_numero, article_numero) et n'a pas de champ version,
l'importeur s'appuie dessus. La mise a jour ne cree donc pas une
deuxieme ligne : l'ancien texte est conserve dans le diff de la
VeilleBO (l'archive consultable) et l'article est mis a jour sur
place. Un article nouveau (AJOUTE) cree bien une ligne. Un article
abroge garde sa ligne avec le statut abroge.
"""
import difflib
import re
from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db import models, transaction
from django.utils import timezone

from communs.constantes import (
    ARTICLE_ABROGE,
    ARTICLE_EN_VIGUEUR,
    ROLE_ADMIN,
)
from corpus.models import (
    AbonnementDomaineVeille,
    ArchiveArticleBO,
    ArticleBO,
    NotificationVeilleBO,
    VeilleBO,
)
from journal.models import JournalHorodate

NATURE_AJOUTE = "AJOUTE"
NATURE_MODIFIE = "MODIFIE"
NATURE_ABROGE = "ABROGE"
NATURES = (NATURE_AJOUTE, NATURE_MODIFIE, NATURE_ABROGE)


def preparer_brouillon_veille(
    domaine,
    article_existant,
    loi_numero,
    article_numero,
    bo_numero,
    bo_date,
    texte_arabe_nouveau,
    traduction_fr_nouvelle="",
    nature=None,
    avis_avocat_recu=False,
):
    """Cree un brouillon de mise a jour avec un diff article par
    article. Ne publie jamais automatiquement.

    Nature : AJOUTE si aucun article existant (article nouveau),
    MODIFIE sinon. Passer nature ABROGE pour une abrogation (avec
    l'article existant). Pour AJOUTE, loi_numero et article_numero
    sont obligatoires.
    """
    if nature is not None and nature not in NATURES:
        raise ValueError("Nature de changement inconnue.")
    if nature == NATURE_ABROGE and article_existant is None:
        raise ValueError("Une abrogation exige un article existant.")
    if article_existant is None and (not loi_numero or not article_numero):
        raise ValueError(
            "Un article nouveau exige son numero de loi et son "
            "numero d'article."
        )
    if nature is None:
        nature = NATURE_AJOUTE if article_existant is None else NATURE_MODIFIE

    ancien_texte = article_existant.texte_arabe if article_existant else ""
    lignes_diff = list(
        difflib.unified_diff(
            ancien_texte.splitlines(),
            texte_arabe_nouveau.splitlines(),
            fromfile="Version actuelle BO",
            tofile=f"Nouveau BO {bo_numero}",
            lineterm="",
        )
    )
    diff_structure = {
        "nature": nature,
        "ancien_texte_arabe": ancien_texte,
        "nouveau_texte_arabe": texte_arabe_nouveau,
        "lignes_diff": lignes_diff,
    }

    return VeilleBO.objects.create(
        domaine=domaine,
        article=article_existant,
        bo_numero_detecte=bo_numero,
        bo_date_source=bo_date,
        loi_numero=loi_numero,
        article_numero=article_numero,
        nature_changement=nature,
        texte_arabe_nouveau=texte_arabe_nouveau,
        traduction_fr_nouvelle=traduction_fr_nouvelle,
        diff_details=diff_structure,
        avis_avocat_recu=avis_avocat_recu,
        statut="detecte",
    )


def preparer_brouillon_abrogation(
    domaine, article_existant, bo_numero, bo_date
):
    """Brouillon d'abrogation d'un article existant."""
    return preparer_brouillon_veille(
        domaine=domaine,
        article_existant=article_existant,
        loi_numero=article_existant.loi_numero,
        article_numero=article_existant.article_numero,
        bo_numero=bo_numero,
        bo_date=bo_date,
        texte_arabe_nouveau="",
        nature=NATURE_ABROGE,
    )


@transaction.atomic
def publier_mise_a_jour_bo(
    veille, admin_user, confirmation_humaine, validateur_bo=None
):
    """Applique la regle stricte : rien n'est publie sans validation
    humaine explicite et sans avis ecrit de l'avocat. L'ancienne
    version reste archivee dans le diff de la veille et consultable.

    Retourne un dict avec statut : REFUSE (non admin et sans
    validateur_bo), BLOQUE (validation ou avis manquant), DEJA_PUBLIEE
    (veille deja publiee, refus propre sans exception) ou PUBLIE.
    """
    if validateur_bo is not None:
        acteur_publication = validateur_bo
    else:
        if admin_user is None or getattr(admin_user, "role", None) != ROLE_ADMIN:
            return {
                "statut": "REFUSE",
                "message": "Seul un administrateur habilite peut "
                "publier une mise a jour BO.",
            }
        acteur_publication = admin_user

    if veille.statut == "publie":
        return {
            "statut": "DEJA_PUBLIEE",
            "message": "Cette veille est deja publiee.",
        }
    if not confirmation_humaine or not veille.avis_avocat_recu:
        return {
            "statut": "BLOQUE",
            "message": "Publication bloquee : la verification "
            "humaine et l'avis ecrit de l'avocat sont obligatoires.",
        }

    maintenant = timezone.now()
    nature = (veille.diff_details or {}).get("nature")
    article = veille.article

    if nature == NATURE_AJOUTE:
        if ArticleBO.objects.filter(
            loi_numero=veille.loi_numero,
            article_numero=veille.article_numero,
        ).exists():
            return {
                "statut": "ERREUR",
                "message": "Cet article existe deja dans le corpus.",
            }
        article = ArticleBO.objects.create(
            domaine=veille.domaine,
            loi_numero=veille.loi_numero,
            loi_nom="",
            article_numero=veille.article_numero,
            texte_arabe=veille.texte_arabe_nouveau,
            traduction_francaise=veille.traduction_fr_nouvelle,
            bo_numero=veille.bo_numero_detecte,
            bo_date=veille.bo_date_source,
            statut=ARTICLE_EN_VIGUEUR,
            date_verification=veille.bo_date_source,
        )
    elif nature == NATURE_ABROGE:
        if article is None:
            return {
                "statut": "ERREUR",
                "message": "Abrogation sans article existant.",
            }
        article.statut = ARTICLE_ABROGE
        article.bo_numero = veille.bo_numero_detecte
        article.bo_date = veille.bo_date_source
        article.date_verification = veille.bo_date_source
        article.save()
    else:
        if article is None:
            return {
                "statut": "ERREUR",
                "message": "Modification sans article existant.",
            }
        article.texte_arabe = veille.texte_arabe_nouveau
        article.traduction_francaise = veille.traduction_fr_nouvelle
        article.bo_numero = veille.bo_numero_detecte
        article.bo_date = veille.bo_date_source
        article.date_verification = veille.bo_date_source
        article.save()

    veille.statut = "publie"
    veille.verificateur = acteur_publication
    veille.date_publication = maintenant
    veille.save()

    if veille.avis_avocat_recu:
        # Alerte d'impact (lot dev3, paquet 1) : branchement en
        # import local apres la sauvegarde du statut publie.
        from dossiers.services_alerte_impact import (
            emettre_alertes_impact_veille_bo,
        )

        emettre_alertes_impact_veille_bo(veille)

    JournalHorodate.objects.create(
        evenement=JournalHorodate.EVENEMENT_PUBLICATION_MAJ_BO,
        acteur=acteur_publication,
        details={
            "veille_id": veille.id,
            "nature": nature,
            "numero_bo": veille.bo_numero_detecte,
            "domaine": veille.domaine.slug if veille.domaine else None,
            "article_id": article.id if article else None,
            "ancien_texte_conserve": True,
        },
        article=article,
    )

    return {
        "statut": "PUBLIE",
        "veille_id": veille.id,
        "article_id": article.id if article else None,
    }
def cle_tri_naturel_article(article_numero):
    """Cle de tri naturel d'un numero d'article : 1, 2, 10 et non
    1, 10, 2. Les groupes de chiffres sont compares comme des
    entiers, le reste comme du texte."""
    parties = re.split(r"(\d+)", str(article_numero))
    return tuple(
        int(partie) if partie.isdigit() else partie for partie in parties
    )


def _cle_article(dict_article):
    """Cle de tri d'un dict article : loi puis numero en tri naturel."""
    return (
        dict_article.get("loi_numero", ""),
        cle_tri_naturel_article(dict_article.get("article_numero", "")),
    )


def calculer_diff_articles(articles_avant, articles_apres):
    """Diff article par article entre deux listes de dicts
    (loi_numero, article_numero, texte). Retourne un dict avec
    trois listes triees en ordre naturel :

    - ajoutes : presents apres seulement (dicts apres) ;
    - modifies : meme loi et article, texte different (dicts apres) ;
    - abroges : presents avant seulement (dicts avant).

    Le resultat est deterministe : meme entree, meme ordre.
    """
    avant = {
        (item.get("loi_numero", ""), item.get("article_numero", "")): item
        for item in articles_avant
    }
    apres = {
        (item.get("loi_numero", ""), item.get("article_numero", "")): item
        for item in articles_apres
    }
    ajoutes = [
        item for cle, item in apres.items() if cle not in avant
    ]
    modifies = [
        item
        for cle, item in apres.items()
        if cle in avant and item.get("texte", "") != avant[cle].get("texte", "")
    ]
    abroges = [
        item for cle, item in avant.items() if cle not in apres
    ]
    return {
        "ajoutes": sorted(ajoutes, key=_cle_article),
        "modifies": sorted(modifies, key=_cle_article),
        "abroges": sorted(abroges, key=_cle_article),
    }


# Messages de notification en 4 langues, courts et factuels.
# Codes utilises : fr, ar, dar (darija), en.
MESSAGES_NOTIFICATIONS = {
    "fr": (
        "Mise a jour dans {domaine}",
        "L'article {article} de la loi {loi} a ete mis a jour. "
        "Consultez la plateforme pour lire le nouveau texte.",
    ),
    "ar": (
        "تحديث جديد في {domaine}",
        "تم تحديث المادة {article} من القانون {loi}. "
        "راجع المنصة لقراءة النص الجديد.",
    ),
    "dar": (
        "Tahdit jdid f {domaine}",
        "L'article {article} dyal {loi} tbaddal. "
        "Chouf lplatform bach tqra nass jdid.",
    ),
    "en": (
        "Update in {domaine}",
        "Article {article} of {loi} was updated. "
        "Check the platform to read the new text.",
    ),
}
LANGUES_NOTIFICATIONS = ("fr", "ar", "dar", "en")


def _normaliser_langue(langue_preferee):
    """Code de langue de notification : fr, ar, dar ou en.
    La darija est stockee dar sur le compte, darija est acceptee
    aussi. Toute autre valeur replie sur fr."""
    valeur = (langue_preferee or "").strip().lower()
    if valeur in ("darija", "dar"):
        return "dar"
    if valeur in LANGUES_NOTIFICATIONS:
        return valeur
    return "fr"


def _nom_domaine_langue(domaine, langue):
    """Nom du domaine dans la langue de notification, avec repli
    sur le nom francais si la traduction manque."""
    noms = domaine.nom_i18n or {}
    if langue in ("ar", "dar"):
        nom = noms.get(langue) or noms.get("ar")
        if nom:
            return nom
    return domaine.nom


def _creer_notifications_veille(article):
    """Cree une notification par abonne actif du domaine de
    l'article, dans sa langue preferee (repli fr). Appelee
    uniquement apres publication, jamais avant."""
    domaine = article.domaine
    if domaine is None:
        return []
    notifications = []
    abonnements = (
        AbonnementDomaineVeille.objects.filter(
            domaine=domaine, actif=True
        )
        .select_related("utilisateur")
        .order_by("utilisateur__email")
    )
    for abonnement in abonnements:
        langue = _normaliser_langue(
            abonnement.utilisateur.langue_preferee
        )
        titre_modele, corps_modele = MESSAGES_NOTIFICATIONS[langue]
        donnees = {
            "domaine": _nom_domaine_langue(domaine, langue),
            "article": article.article_numero,
            "loi": article.loi_numero,
        }
        notifications.append(
            NotificationVeilleBO.objects.create(
                domaine=domaine,
                utilisateur=abonnement.utilisateur,
                langue=langue,
                titre=titre_modele.format(**donnees),
                corps=corps_modele.format(**donnees),
            )
        )
    return notifications


@transaction.atomic
def publier_article_bo_avec_archivage(
    article,
    nouveau_texte_arabe,
    nouvelle_traduction_fr,
    validation_humaine,
    avis_ecrit_avocat,
):
    """Publie une mise a jour d'article BO avec archivage de
    l'ancienne version et notification des abonnes.

    Garde stricte : sans validation humaine explicite OU sans avis
    ecrit de l'avocat, PermissionDenied est levee et rien n'a lieu :
    aucune publication, aucune archive, aucune notification.

    Sinon, dans une seule transaction : l'ancienne version est
    archivee (version = nombre d'archives existantes + 1),
    l'article est mis a jour (nouveaux textes, statut en vigueur,
    date de verification = aujourd'hui), puis les abonnes actifs
    du domaine sont notifies dans leur langue.
    """
    if not validation_humaine or not avis_ecrit_avocat:
        raise PermissionDenied(
            "Publication bloquee : la validation humaine et "
            "l'avis ecrit de l'avocat sont obligatoires."
        )

    archive = ArchiveArticleBO.objects.create(
        article=article,
        version_numero=ArchiveArticleBO.objects.filter(
            article=article
        ).count()
        + 1,
        texte_arabe_archive=article.texte_arabe,
        traduction_francaise_archive=article.traduction_francaise,
        bo_numero=article.bo_numero,
        bo_date=article.bo_date,
        bo_page=article.bo_page,
        publie_le=timezone.now(),
    )

    article.texte_arabe = nouveau_texte_arabe
    article.traduction_francaise = nouvelle_traduction_fr
    article.statut = ARTICLE_EN_VIGUEUR
    article.date_verification = timezone.localdate()
    article.save()

    notifications = _creer_notifications_veille(article)

    return {
        "article_id": article.id,
        "archive_id": archive.id,
        "version_numero": archive.version_numero,
        "notifications": len(notifications),
    }


def detecter_articles_a_reverifier(queryset_articles, jours=180):
    """Articles dont la date de verification est plus vieille que
    aujourd'hui moins le nombre de jours donne (180 par defaut),
    ainsi que les articles jamais verifies (date absente).
    Detection seulement : aucune publication, aucun appel externe."""
    seuil = timezone.localdate() - timedelta(days=jours)
    return queryset_articles.filter(
        models.Q(date_verification__isnull=True)
        | models.Q(date_verification__lt=seuil)
    )


# ---------------------------------------------------------------------------
# Chantier 1 : telechargement HTTP reel des nouveaux BO (sgg.gov.ma).
#
# Ce bloc ajoute le fetch reel sans toucher au code ci-dessus. Regles :
# - aucun appel reseau dans les tests (urllib est simule par mock) ;
# - HTTPS d'abord, repli HTTP ensuite, protocole utilise journalise
#   dans le resultat rendu (jamais de publication ici) ;
# - un PDF n'est conserve que s'il commence par %PDF, s'il n'est
#   pas vide et si son content-type, quand le serveur en envoie
#   un, mentionne bien pdf ;
# - les brouillons proposes passent par preparer_brouillon_veille
#   (diff P1.7) avec le statut "detecte" : rien n'est publie, la
#   porte P1.7 (validation humaine + avis ecrit de l'avocat) reste
#   la seule voie de publication ;
# - pas de dependance nouvelle : urllib de la bibliotheque standard
#   seulement, pas de Celery, aucun secret en dur.
# ---------------------------------------------------------------------------

import urllib.error
import urllib.request
from pathlib import Path

from django.conf import settings

from communs.validateurs import verifier_url_bo_officielle

HOTE_BO_FETCH = "www.sgg.gov.ma"
ANNEE_BASCULE_BO_RECENT = 2022
LANGUES_BO = ("ar", "fr")
DELAI_FETCH_BO_SECONDES = 30
AGENT_UTILISATEUR_FETCH_BO = (
    "Mizane/1.0 (veille Bulletin officiel)"
)
TAILLE_MAX_PDF_OCTETS = 200 * 1024 * 1024


def _motif_bo_pdf(bo_numero, bo_annee, langue):
    """Chemin du PDF sur sgg.gov.ma, selon les motifs verifies.

    Arabe recent (annee 2022 et apres) : /BO/AR/3111/{annee}/.
    Arabe ancien : /BO/bo_ar/{annee}/.
    Francais : /BO/FR/2873/{annee}/ (motif verifie pour les
    editions recentes ; les editions francaises anciennes
    suivent un autre motif, non couvert ici).
    """
    numero = str(bo_numero).strip()
    annee = int(bo_annee)
    if langue == "fr":
        return f"/BO/FR/2873/{annee}/BO_{numero}_Fr.pdf"
    if annee >= ANNEE_BASCULE_BO_RECENT:
        return f"/BO/AR/3111/{annee}/BO_{numero}_Ar.pdf"
    return f"/BO/bo_ar/{annee}/BO_{numero}_Ar.pdf"


def construire_urls_bo_pdf(bo_numero, bo_annee, langue="ar"):
    """Liste des URL candidates d'un BO, HTTPS d'abord puis HTTP.

    L'hote de chaque URL est valide par le validateur central
    (hote exact sgg.gov.ma ou www.sgg.gov.ma, jamais un prefixe).
    """
    if langue not in LANGUES_BO:
        raise ValueError("Langue de BO inconnue (ar ou fr).")
    numero = str(bo_numero).strip()
    if not numero:
        raise ValueError("Numero de BO obligatoire.")
    chemin = _motif_bo_pdf(numero, bo_annee, langue)
    urls = []
    for schema in ("https", "http"):
        url = f"{schema}://{HOTE_BO_FETCH}{chemin}"
        verifier_url_bo_officielle(url)
        urls.append(url)
    return urls


def construire_url_bo_pdf(bo_numero, bo_annee, langue="ar"):
    """URL principale d'un BO (HTTPS, premier motif)."""
    return construire_urls_bo_pdf(bo_numero, bo_annee, langue)[0]


def dossier_bo_pdf_defaut():
    """Dossier local des PDF BO : ~/workspace/mizane/bo-pdf/.

    Ancre a settings.BASE_DIR (plateforme/), jamais au repertoire
    courant : BASE_DIR.parent est la racine du projet Mizane.
    """
    return Path(settings.BASE_DIR).parent / "bo-pdf"


def nom_fichier_bo_pdf(bo_numero, langue="ar"):
    """Nom local d'un PDF BO : bo-{numero}-{langue}.pdf."""
    numero = str(bo_numero).strip().lower()
    return f"bo-{numero}-{langue}.pdf"


def chemin_bo_pdf(bo_numero, dossier=None, langue="ar"):
    """Chemin local complet d'un PDF BO."""
    dossier = Path(dossier) if dossier is not None else (
        dossier_bo_pdf_defaut()
    )
    return dossier / nom_fichier_bo_pdf(bo_numero, langue)


def normaliser_numero_bo(valeur):
    """Numero de BO normalise pour comparaison : minuscules,
    prefixe BO et espaces retires. Exemples : "BO 7485" donne
    "7485", "7536" donne "7536"."""
    texte = str(valeur or "").strip().lower()
    texte = re.sub(r"^bo[\s.]*", "", texte)
    return texte.replace(" ", "")


def lister_bo_connus(dossier=None):
    """Numeros des BO deja presents dans le dossier local,
    lus depuis les noms de fichiers bo-{numero}-{langue}.pdf."""
    dossier = Path(dossier) if dossier is not None else (
        dossier_bo_pdf_defaut()
    )
    connus = set()
    if not dossier.is_dir():
        return connus
    for fichier in dossier.glob("bo-*.pdf"):
        nom = fichier.name[3:-4]
        if nom.endswith("-ar"):
            connus.add(nom[:-3])
        elif nom.endswith("-fr"):
            connus.add(nom[:-3])
    return connus


def bo_deja_connu(bo_numero, dossier=None):
    """Vrai si le BO est deja connu : fichier local present, ou
    numero deja reference par un article du corpus."""
    numero = normaliser_numero_bo(bo_numero)
    if numero in lister_bo_connus(dossier):
        return True
    for valeur in ArticleBO.objects.values_list(
        "bo_numero", flat=True
    ):
        if normaliser_numero_bo(valeur) == numero:
            return True
    return False


def _reponse_est_pdf_valide(contenu, type_contenu):
    """Validation d'un PDF telecharge : contenu non vide,
    en-tete %PDF, et content-type pdf quand le serveur en
    envoie un (absent : on se fie a l'en-tete %PDF seul)."""
    if not contenu:
        return False
    if not contenu.startswith(b"%PDF"):
        return False
    if type_contenu and "pdf" not in type_contenu.lower():
        return False
    return True


def _type_contenu_reponse(reponse):
    """Content-Type brut de la reponse, ou None si absent."""
    en_tetes = getattr(reponse, "headers", None)
    if en_tetes is None:
        return None
    try:
        return en_tetes.get("Content-Type")
    except Exception:
        return None


def telecharger_bo_pdf(
    bo_numero,
    bo_annee,
    dossier=None,
    langue="ar",
    delai_secondes=DELAI_FETCH_BO_SECONDES,
    fonction_ouverture=None,
):
    """Telecharge le PDF d'un BO depuis sgg.gov.ma.

    Essaie HTTPS puis HTTP (repli consigne dans le resultat).
    Ne leve jamais d'exception pour un echec reseau : le
    resultat porte le statut ECHEC et la liste des erreurs.
    Un fichier deja present et valide n'est pas re-telecharge
    (statut DEJA_PRESENT, aucun appel HTTP). Le fichier est
    ecrit via un fichier temporaire puis renomme : aucun
    fichier partiel n'est conserve en cas d'echec.

    Retourne un dict : statut (TELECHARGE, DEJA_PRESENT ou
    ECHEC), chemin, url_utilisee, protocole, taille_octets,
    erreurs.
    """
    numero = str(bo_numero).strip()
    chemin = chemin_bo_pdf(numero, dossier=dossier, langue=langue)
    if chemin.is_file():
        try:
            contenu_existant = chemin.read_bytes()
        except OSError:
            contenu_existant = b""
        if _reponse_est_pdf_valide(contenu_existant, None):
            return {
                "statut": "DEJA_PRESENT",
                "bo_numero": numero,
                "langue": langue,
                "chemin": str(chemin),
                "url_utilisee": None,
                "protocole": None,
                "taille_octets": len(contenu_existant),
                "erreurs": [],
            }

    ouvrir = fonction_ouverture or urllib.request.urlopen
    urls = construire_urls_bo_pdf(numero, bo_annee, langue)
    erreurs = []
    for url in urls:
        protocole = url.split("://", 1)[0]
        requete = urllib.request.Request(
            url,
            headers={"User-Agent": AGENT_UTILISATEUR_FETCH_BO},
        )
        try:
            with ouvrir(requete, timeout=delai_secondes) as reponse:
                statut_http = getattr(reponse, "status", 200)
                if statut_http != 200:
                    erreurs.append(
                        f"{protocole} : statut HTTP {statut_http}."
                    )
                    continue
                contenu = reponse.read(TAILLE_MAX_PDF_OCTETS + 1)
        except Exception as erreur:
            erreurs.append(
                f"{protocole} : {type(erreur).__name__} : "
                f"{str(erreur)[:200]}"
            )
            continue
        if len(contenu) > TAILLE_MAX_PDF_OCTETS:
            erreurs.append(
                f"{protocole} : PDF trop gros "
                f"(limite {TAILLE_MAX_PDF_OCTETS} octets)."
            )
            continue
        if not _reponse_est_pdf_valide(
            contenu, _type_contenu_reponse(reponse)
        ):
            erreurs.append(
                f"{protocole} : contenu recu invalide "
                "(pas un PDF : en-tete ou content-type)."
            )
            continue
        try:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            temporaire = chemin.parent / ("." + chemin.name + ".tmp")
            temporaire.write_bytes(contenu)
            temporaire.replace(chemin)
        except OSError as erreur:
            erreurs.append(
                f"{protocole} : ecriture impossible : {erreur}"
            )
            continue
        return {
            "statut": "TELECHARGE",
            "bo_numero": numero,
            "langue": langue,
            "chemin": str(chemin),
            "url_utilisee": url,
            "protocole": protocole,
            "taille_octets": len(contenu),
            "erreurs": erreurs,
        }
    return {
        "statut": "ECHEC",
        "bo_numero": numero,
        "langue": langue,
        "chemin": None,
        "url_utilisee": None,
        "protocole": None,
        "taille_octets": 0,
        "erreurs": erreurs,
    }


def extraire_articles_bo_pdf(chemin_pdf):
    """Extrait les articles d'un PDF BO, au mieux.

    Decoupe le texte extrait (pypdf) a chaque marqueur
    "Article N" ou "المادة N". Le numero de loi est cherche
    dans le texte ("Loi NN-NN") et attribue a tous les
    articles trouves quand il est present ; sinon il reste
    vide et les articles nouveaux sans loi sont ignores par
    proposer_brouillons_bo (jamais de brouillon AJOUTE sans
    numero de loi). Retourne une liste de dicts (loi_numero,
    article_numero, texte, traduction_fr), vide si rien
    d'exploitable ou si pypdf est absent. Le texte extrait
    d'un PDF arabe peut etre degrade (ordre des lettres) :
    il doit etre re-verifie par un humain avant toute
    validation de brouillon.
    """
    try:
        from pypdf import PdfReader
    except ImportError:
        return []
    try:
        lecteur = PdfReader(str(chemin_pdf))
        pages = [page.extract_text() or "" for page in lecteur.pages]
    except Exception:
        return []
    texte = "\n".join(pages)
    trouve_loi = re.search(r"[Ll]oi\s+(\d+-\d+)", texte)
    loi_numero = f"Loi {trouve_loi.group(1)}" if trouve_loi else ""
    marqueurs = list(
        re.finditer(
            r"(?:Article\s+(\d[\w-]*)|المادة\s+(\d[\w-]*))",
            texte,
        )
    )
    articles = []
    for indice, marqueur in enumerate(marqueurs):
        numero = marqueur.group(1) or marqueur.group(2)
        debut = marqueur.end()
        fin = (
            marqueurs[indice + 1].start()
            if indice + 1 < len(marqueurs)
            else len(texte)
        )
        contenu = re.sub(r"\s+", " ", texte[debut:fin]).strip()
        if len(contenu) < 5:
            continue
        articles.append(
            {
                "loi_numero": loi_numero,
                "article_numero": numero,
                "texte": contenu,
                "traduction_fr": "",
            }
        )
    return articles


def proposer_brouillons_bo(
    domaine,
    bo_numero,
    bo_date,
    articles_nouveaux,
    articles_avant=None,
):
    """Propose les brouillons de mise a jour pour un BO
    telecharge, via le diff P1.7 (calculer_diff_articles) et
    preparer_brouillon_veille. Ne publie jamais : chaque
    brouillon est cree avec le statut "detecte", et la
    publication reste bloquee sans validation humaine et sans
    avis ecrit de l'avocat.

    articles_nouveaux : liste de dicts (loi_numero,
    article_numero, texte, traduction_fr). articles_avant :
    meme forme ; par defaut, les articles du domaine donne
    (ou tout le corpus si domaine est None). Un article
    AJOUTE sans numero de loi est ignore (jamais de brouillon
    sans loi) et liste dans ignores_sans_loi.

    Retourne un dict : brouillons (liste de VeilleBO),
    ajoutes, modifies, abroges (comptes du diff),
    ignores_sans_loi.
    """
    if articles_avant is None:
        queryset = ArticleBO.objects.all()
        if domaine is not None:
            queryset = queryset.filter(domaine=domaine)
        articles_avant = [
            {
                "loi_numero": article.loi_numero,
                "article_numero": article.article_numero,
                "texte": article.texte_arabe,
            }
            for article in queryset
        ]
    diff = calculer_diff_articles(articles_avant, articles_nouveaux)
    brouillons = []
    ignores = []
    for item in diff["ajoutes"]:
        loi = (item.get("loi_numero") or "").strip()
        if not loi:
            ignores.append(item)
            continue
        brouillons.append(
            preparer_brouillon_veille(
                domaine=domaine,
                article_existant=None,
                loi_numero=loi,
                article_numero=item.get("article_numero", ""),
                bo_numero=bo_numero,
                bo_date=bo_date,
                texte_arabe_nouveau=item.get("texte", ""),
                traduction_fr_nouvelle=item.get(
                    "traduction_fr", ""
                ),
            )
        )
    for item in diff["modifies"]:
        article = ArticleBO.objects.filter(
            loi_numero=item.get("loi_numero", ""),
            article_numero=item.get("article_numero", ""),
        ).first()
        if article is None:
            loi = (item.get("loi_numero") or "").strip()
            if not loi:
                ignores.append(item)
                continue
            brouillons.append(
                preparer_brouillon_veille(
                    domaine=domaine,
                    article_existant=None,
                    loi_numero=loi,
                    article_numero=item.get("article_numero", ""),
                    bo_numero=bo_numero,
                    bo_date=bo_date,
                    texte_arabe_nouveau=item.get("texte", ""),
                    traduction_fr_nouvelle=item.get(
                        "traduction_fr", ""
                    ),
                )
            )
            continue
        brouillons.append(
            preparer_brouillon_veille(
                domaine=domaine,
                article_existant=article,
                loi_numero=article.loi_numero,
                article_numero=article.article_numero,
                bo_numero=bo_numero,
                bo_date=bo_date,
                texte_arabe_nouveau=item.get("texte", ""),
                traduction_fr_nouvelle=item.get(
                    "traduction_fr", ""
                ),
            )
        )
    for item in diff["abroges"]:
        article = ArticleBO.objects.filter(
            loi_numero=item.get("loi_numero", ""),
            article_numero=item.get("article_numero", ""),
        ).first()
        if article is None:
            continue
        brouillons.append(
            preparer_brouillon_abrogation(
                domaine, article, bo_numero, bo_date
            )
        )
    return {
        "brouillons": brouillons,
        "ajoutes": len(diff["ajoutes"]),
        "modifies": len(diff["modifies"]),
        "abroges": len(diff["abroges"]),
        "ignores_sans_loi": ignores,
    }
