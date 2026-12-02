"""Parcours guide WhatsApp en mode simulation (paquet 3).

Cinq etapes a choix, dans les quatre langues : accueil et langue,
orientation par l'arbre E1 (moteur.services_e1), rappel de delai
(alertes.DetailDelai), alerte publiee (gabarits deterministes du
lot 1) et code de paiement en especes (paiements.initier_paiement).
Bascule vers le web mobile pour les ecrans longs (lecture d'un
texte, depot au coffre, dossier), avec reprise du fil ensuite.

Mode simulation uniquement : la passerelle de simulation
n'effectue AUCUN appel reseau. L'envoi reel via Meta (compte
WhatsApp Business) ne sera active qu'apres la creation de la
societe, par la passerelle paiements.services_whatsapp, qui refuse
tout envoi sans jeton configure.

Integration du 21 novembre 2026 : livraison de dev3 corrigee contre
le code reel (migration regeneree, nature de changement « modifie »
et non « modification », noms d'URL reels de bascule, date limite
lue sur date_limite_saisie, reponses E1 rangees sous l'id du noeud
attendu par qualifier_par_arbre_e1, reprise possible d'un fil
abandonne, evenements inscrits au journal avec leurs constantes).
"""
import re

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from alertes.models import DetailDelai
from communs.constantes import (
    LANGUE_AR,
    LANGUE_DARIJA,
    LANGUE_EN,
    LANGUE_FR,
    MOYEN_ESPECES,
)
from dossiers.gabarits_alerte_impact import (
    construire_libelles_4_langues,
    valider_libelle_deterministe,
)
from journal.models import JournalHorodate
from moteur.models import SessionDiagnostic, obtenir_ou_reprendre_session
from moteur.services_e1 import qualifier_par_arbre_e1
from paiements.models import Abonnement
from paiements.services import initier_paiement
from paiements.services_rappels import PasserelleWhatsApp
from parcours.models import FilWhatsAppGuide, TraceEnvoiWhatsAppGuide
from parcours.services import contenu_parcours

EVENEMENT_WHATSAPP_SIMULE = JournalHorodate.EVENEMENT_WHATSAPP_GUIDE_SIMULE
EVENEMENT_WHATSAPP_BASCULE = JournalHorodate.EVENEMENT_WHATSAPP_GUIDE_BASCULE

_RE_TIRETS = re.compile(r"[—–]")


def nettoyer_sans_tiret_cadratin(texte: str) -> str:
    """Adaptateur de canal : les tirets cadratins et demi-cadratins
    sont remplaces par un tiret simple avant envoi. Les gabarits du
    projet n'en contiennent aucun ; ce filet ne sert que pour les
    textes dynamiques (mentions de delai, libelles de parcours)."""
    if not texte:
        return ""
    return _RE_TIRETS.sub("-", str(texte))


def _texte_propre(texte: str) -> str:
    """Pour les textes entierement statiques : nettoyage des tirets
    puis validation deterministe complete (motifs interdits)."""
    nettoye = nettoyer_sans_tiret_cadratin(texte).strip()
    if nettoye:
        valider_libelle_deterministe(nettoye)
    return nettoye


def _assembler(texte: str) -> str:
    """Pour les messages assemblant un gabarit et des donnees
    calculees (date limite d'un delai, code de paiement, URL) :
    nettoyage des tirets seulement. La validation anti-motifs ne
    s'applique pas aux donnees : une date limite calculee contient
    legitimement une annee, comme l'URL du BO au lot 1."""
    return nettoyer_sans_tiret_cadratin(texte).strip()


# ---------------------------------------------------------------------------
# Passerelle de simulation
# ---------------------------------------------------------------------------


class PasserelleWhatsAppSimulation(PasserelleWhatsApp):
    """Passerelle WhatsApp SIMULEE : aucun appel reseau.

    Chaque envoi est conserve en memoire (attribut envois) et trace
    en base par le service. Elle permet de tester tout le parcours
    guide avant l'activation du compte WhatsApp Business.
    """

    def __init__(self):
        self.envois = []

    def envoyer(self, destinataire: str, message: str):
        if not destinataire:
            return False, "Destinataire manquant pour la simulation."
        if not message or not str(message).strip():
            return False, "Message vide pour la simulation."
        self.envois.append(
            {
                "destinataire": destinataire,
                "message": str(message),
                "mode": TraceEnvoiWhatsAppGuide.MODE_SIMULATION,
                "horodatage": timezone.now(),
            }
        )
        return True, ""


# ---------------------------------------------------------------------------
# Gabarits deterministes du parcours
# ---------------------------------------------------------------------------

GABARITS_ACCUEIL = {
    LANGUE_FR: (
        "Bienvenue sur Mizane. Choisissez votre langue : "
        "1=Francais, 2=Arabe, 3=Darija, 4=Anglais."
    ),
    LANGUE_AR: (
        "مرحبا بكم في ميزان. اختاروا اللغة: "
        "1=الفرنسية، 2=العربية، 3=الدارجة، 4=الإنجليزية."
    ),
    LANGUE_DARIJA: (
        "Merhba bik f Mizane. Khtar lugha dyalek : "
        "1=Francais, 2=Arabe, 3=Darija, 4=Anglais."
    ),
    LANGUE_EN: (
        "Welcome to Mizane. Choose your language: "
        "1=French, 2=Arabic, 3=Darija, 4=English."
    ),
}


def obtenir_gabarit_accueil(langue: str) -> str:
    code = langue if langue in GABARITS_ACCUEIL else LANGUE_FR
    texte = GABARITS_ACCUEIL[code]
    valider_libelle_deterministe(texte)
    return texte


CHOIX_LANGUE_MAP = {
    "1": LANGUE_FR,
    "fr": LANGUE_FR,
    "francais": LANGUE_FR,
    "2": LANGUE_AR,
    "ar": LANGUE_AR,
    "arabe": LANGUE_AR,
    "3": LANGUE_DARIJA,
    "dar": LANGUE_DARIJA,
    "darija": LANGUE_DARIJA,
    "4": LANGUE_EN,
    "en": LANGUE_EN,
    "anglais": LANGUE_EN,
    "english": LANGUE_EN,
}

ORDRE_ETAPES = [
    FilWhatsAppGuide.ETAPE_ACCUEIL_LANGUE,
    FilWhatsAppGuide.ETAPE_ORIENTATION_E1,
    FilWhatsAppGuide.ETAPE_RAPPEL_DELAI,
    FilWhatsAppGuide.ETAPE_ALERTE_PUBLIEE,
    FilWhatsAppGuide.ETAPE_PAIEMENT_ESPECES,
]

GABARITS_ETAPES = {
    FilWhatsAppGuide.ETAPE_ACCUEIL_LANGUE: {
        LANGUE_FR: "Bienvenue sur Mizane. Repondez 1=Francais, 2=Arabe, 3=Darija, 4=Anglais.",
        LANGUE_AR: "مرحبا بكم في ميزان. أجيبوا: 1=الفرنسية، 2=العربية، 3=الدارجة، 4=الإنجليزية.",
        LANGUE_DARIJA: "Merhba bik f Mizane. Jaweb: 1=Francais, 2=Arabe, 3=Darija, 4=Anglais.",
        LANGUE_EN: "Welcome to Mizane. Reply 1=French, 2=Arabic, 3=Darija, 4=English.",
    },
    FilWhatsAppGuide.ETAPE_ORIENTATION_E1: {
        LANGUE_FR: "Orientation: repondez au choix propose pour identifier votre domaine.",
        LANGUE_AR: "التوجيه: أجيبوا على الاختيار المقترح لتحديد المجال.",
        LANGUE_DARIJA: "Tawjih: jaweb 3la likhtiyar bach n3erfo lmajal dyalek.",
        LANGUE_EN: "Guidance: reply to the proposed choice to identify your area.",
    },
    FilWhatsAppGuide.ETAPE_RAPPEL_DELAI: {
        LANGUE_FR: "Rappel de delai: {detail}",
        LANGUE_AR: "تذكير بالآجال: {detail}",
        LANGUE_DARIJA: "Tadkir b l ajal: {detail}",
        LANGUE_EN: "Deadline reminder: {detail}",
    },
    FilWhatsAppGuide.ETAPE_ALERTE_PUBLIEE: {
        LANGUE_FR: "{titre}\n{corps}",
        LANGUE_AR: "{titre}\n{corps}",
        LANGUE_DARIJA: "{titre}\n{corps}",
        LANGUE_EN: "{titre}\n{corps}",
    },
    FilWhatsAppGuide.ETAPE_PAIEMENT_ESPECES: {
        LANGUE_FR: "Paiement en especes: presentez ce code a un agent: {code}. Validite 7 jours.",
        LANGUE_AR: "الدفع نقدا: قدموا هذا الرمز لدى وكيل: {code}. الصلاحية 7 أيام.",
        LANGUE_DARIJA: "Khlas b lespeces: werri had lcode 3end l agent: {code}. Salih 7 iyam.",
        LANGUE_EN: "Cash payment: show this code to an agent: {code}. Valid for 7 days.",
    },
    FilWhatsAppGuide.ETAPE_BASCULE_WEB: {
        LANGUE_FR: "Continuez sur le web mobile: {url}",
        LANGUE_AR: "تابعوا على الويب المحمول: {url}",
        LANGUE_DARIJA: "Kammel 3la l web mobile: {url}",
        LANGUE_EN: "Continue on mobile web: {url}",
    },
}


def _gabarit(etape: str, langue: str) -> str:
    par_langue = GABARITS_ETAPES.get(etape, {})
    return par_langue.get(langue) or par_langue.get(LANGUE_FR, "")


def _reponse_normalisee(entree) -> str:
    if entree is None:
        return ""
    return str(entree).strip().lower()


# ---------------------------------------------------------------------------
# Journal
# ---------------------------------------------------------------------------


def enregistrer_evenement_journal(*, evenement, acteur, details, dossier=None):
    """Cree une entree dans JournalHorodate (lecture seule ensuite).

    L'evenement doit etre une des constantes du modele : aucun code
    invente, aucune troncature silencieuse.
    """
    return JournalHorodate.objects.create(
        evenement=evenement,
        acteur=acteur,
        details=details or {},
        dossier=dossier,
    )


# ---------------------------------------------------------------------------
# Gestion du fil
# ---------------------------------------------------------------------------


def obtenir_ou_reprendre_fil(utilisateur, fil_id=None, langue=LANGUE_FR):
    """Retourne le fil actif de l'utilisateur, ou en cree un.

    Un fil abandonne peut etre repris (parcours WhatsApp interrompu
    puis relance) ; un fil termine ne l'est jamais. Le fil cree est
    lie a une SessionDiagnostic reprise ou creee (paquet 2).
    """
    filtres_statut = [
        FilWhatsAppGuide.STATUT_EN_COURS,
        FilWhatsAppGuide.STATUT_BASCULE_WEB,
        FilWhatsAppGuide.STATUT_ABANDONNE,
    ]
    if fil_id is not None:
        fil = (
            FilWhatsAppGuide.objects.filter(
                pk=fil_id, utilisateur=utilisateur, statut__in=filtres_statut
            )
            .order_by("-modifie_le")
            .first()
        )
        if fil is not None:
            return fil
    fil = (
        FilWhatsAppGuide.objects.filter(
            utilisateur=utilisateur, statut__in=filtres_statut
        )
        .order_by("-modifie_le")
        .first()
    )
    if fil is not None:
        return fil
    session = obtenir_ou_reprendre_session(utilisateur=utilisateur, langue=langue)
    fil = FilWhatsAppGuide.objects.create(
        utilisateur=utilisateur,
        session_diagnostic=session,
        langue=langue if langue in dict(GABARITS_ACCUEIL) else LANGUE_FR,
        historique_etapes=[FilWhatsAppGuide.ETAPE_ACCUEIL_LANGUE],
    )
    return fil


def _enregistrer_trace(fil, etape, destinataire, corps, succes, erreur=""):
    return TraceEnvoiWhatsAppGuide.objects.create(
        fil=fil,
        etape=etape,
        destinataire=destinataire,
        corps=corps,
        mode=TraceEnvoiWhatsAppGuide.MODE_SIMULATION,
        statut=(
            TraceEnvoiWhatsAppGuide.STATUT_SIMULE
            if succes
            else TraceEnvoiWhatsAppGuide.STATUT_ECHEC
        ),
        erreur=erreur or "",
    )


def _passer_a_etape(fil, etape_suivante):
    fil.etape_courante = etape_suivante
    historique = list(fil.historique_etapes or [])
    if etape_suivante not in historique:
        historique.append(etape_suivante)
    fil.historique_etapes = historique
    if etape_suivante == FilWhatsAppGuide.ETAPE_BASCULE_WEB:
        fil.statut = FilWhatsAppGuide.STATUT_BASCULE_WEB
    fil.save(
        update_fields=["etape_courante", "historique_etapes", "statut", "modifie_le"]
    )


def reculer_etape(fil):
    """Revient a l'etape precedente du parcours (sauf a l'accueil)."""
    if fil.etape_courante in ORDRE_ETAPES:
        idx = ORDRE_ETAPES.index(fil.etape_courante)
        if idx > 0:
            fil.etape_courante = ORDRE_ETAPES[idx - 1]
    fil.statut = FilWhatsAppGuide.STATUT_EN_COURS
    fil.save(update_fields=["etape_courante", "statut", "modifie_le"])
    return fil


def abandonner_fil(fil):
    fil.statut = FilWhatsAppGuide.STATUT_ABANDONNE
    fil.save(update_fields=["statut", "modifie_le"])
    return fil


def reprendre_fil(fil):
    if fil.statut in (
        FilWhatsAppGuide.STATUT_ABANDONNE,
        FilWhatsAppGuide.STATUT_BASCULE_WEB,
    ):
        fil.statut = FilWhatsAppGuide.STATUT_EN_COURS
        fil.save(update_fields=["statut", "modifie_le"])
    return fil


# ---------------------------------------------------------------------------
# Bascule web mobile
# ---------------------------------------------------------------------------


def basculer_vers_web_mobile(fil, passerelle, type_ecran, objet_id=None):
    """Envoie le lien web mobile adapte a l'ecran long demande.

    Types d'ecran : « texte » (lecture du parcours d'une question),
    « coffre » (depot de pieces), « dossier » (vue du dossier F8).
    Les URL sont construites sur les noms de routes reels de la
    plateforme. La bascule est journalisee.
    """
    if type_ecran == "coffre":
        url = reverse("coffre:accueil")
    elif type_ecran == "texte":
        question_id = objet_id
        if question_id is None and fil.session_diagnostic_id:
            question_id = fil.session_diagnostic.question_id
        if question_id:
            url = reverse("parcours:detail_parcours", args=[question_id])
        else:
            url = reverse("parcours:accueil")
    elif type_ecran == "dossier":
        dossier_id = objet_id
        if dossier_id is None and fil.session_diagnostic_id:
            dossier_id = fil.session_diagnostic.dossier_id
        if dossier_id:
            url = reverse("dossiers:api_voir_dossier_f8", args=[dossier_id])
        else:
            url = reverse("parcours:accueil")
    else:
        url = reverse("parcours:accueil")

    gabarit = _gabarit(FilWhatsAppGuide.ETAPE_BASCULE_WEB, fil.langue)
    corps = _assembler(gabarit.format(url=url))
    destinataire = fil.utilisateur.telephone or ""
    succes, erreur = passerelle.envoyer(destinataire, corps)
    _enregistrer_trace(
        fil, FilWhatsAppGuide.ETAPE_BASCULE_WEB, destinataire, corps, succes, erreur
    )
    fil.contexte_bascule = {
        "type_ecran": type_ecran,
        "objet_id": objet_id,
        "url": url,
        "etape_avant_bascule": fil.etape_courante,
    }
    fil.save(update_fields=["contexte_bascule", "modifie_le"])
    _passer_a_etape(fil, FilWhatsAppGuide.ETAPE_BASCULE_WEB)
    enregistrer_evenement_journal(
        evenement=EVENEMENT_WHATSAPP_BASCULE,
        acteur=fil.utilisateur,
        details={"fil_id": fil.pk, "type_ecran": type_ecran, "url": url},
    )
    return {"url": url, "succes": succes, "erreur": erreur}


# ---------------------------------------------------------------------------
# Etapes du parcours
# ---------------------------------------------------------------------------


def _formater_rappel_delai(detail: DetailDelai, langue: str) -> str:
    if detail is None:
        return _assembler(
            {
                LANGUE_FR: "Aucun delai enregistre.",
                LANGUE_AR: "لا يوجد أجل مسجل.",
                LANGUE_DARIJA: "Ma kayn hta ajal mtsajjel.",
                LANGUE_EN: "No deadline recorded.",
            }.get(langue, "Aucun delai enregistre.")
        )
    date_limite = detail.date_limite_saisie
    if date_limite is None and detail.date_depart and detail.duree_jours:
        from alertes.services import calculer_date_limite

        _calculee, date_limite, _reporte, _mention = calculer_date_limite(
            detail.date_depart, detail.duree_jours
        )
    morceaux = [f"Type: {detail.type_delai}"]
    if date_limite:
        morceaux.append(f"Date limite: {date_limite.isoformat()}")
    if detail.mention_report:
        morceaux.append(detail.mention_report)
    return _assembler(". ".join(morceaux))


def resoudre_type_abonnement_especes(type_abonnement=None) -> str:
    """Retourne un type d'abonnement valide (Abonnement.TYPES).

    A defaut de choix explicite, la formule citoyenne mensuelle :
    c'est la formule d'entree du parcours guide citoyen.
    """
    types_valides = [code for code, _ in Abonnement.TYPES]
    if type_abonnement and type_abonnement in types_valides:
        return type_abonnement
    return Abonnement.TYPE_CITOYEN_MENSUEL


@transaction.atomic
def traiter_etape_whatsapp(
    fil,
    entree,
    passerelle,
    *,
    arbre=None,
    detail_delai=None,
    alerte_ctx=None,
    type_abonnement=None,
):
    """Traite l'etape courante du fil et envoie le message simule.

    Retourne un dict : etape, message envoye, succes, et selon
    l'etape : resultat_e1, delai, alerte ou paiement.
    """
    if fil.statut in (
        FilWhatsAppGuide.STATUT_ABANDONNE,
        FilWhatsAppGuide.STATUT_BASCULE_WEB,
    ):
        reprendre_fil(fil)

    etape = fil.etape_courante
    langue = fil.langue
    destinataire = fil.utilisateur.telephone or ""
    resultat = {"etape": etape}

    if etape == FilWhatsAppGuide.ETAPE_ACCUEIL_LANGUE:
        code = CHOIX_LANGUE_MAP.get(_reponse_normalisee(entree))
        if code:
            fil.langue = code
            langue = code
            fil.save(update_fields=["langue", "modifie_le"])
        corps = _texte_propre(_gabarit(etape, langue))
        resultat["langue"] = langue
        etape_suivante = FilWhatsAppGuide.ETAPE_ORIENTATION_E1

    elif etape == FilWhatsAppGuide.ETAPE_ORIENTATION_E1:
        reponses_e1 = dict(fil.reponses.get("e1") or {})
        if isinstance(entree, dict):
            reponses_e1.update(entree)
        elif entree:
            # La reponse libre est rangee sous l'id du noeud que
            # l'arbre attend, jamais sous une cle inventee.
            avant = qualifier_par_arbre_e1(
                reponses_e1, arbre=arbre, langue=langue, utilisateur=fil.utilisateur
            )
            noeud_attendu = avant.get("noeud_suivant")
            if noeud_attendu:
                reponses_e1[str(noeud_attendu)] = entree
        res_e1 = qualifier_par_arbre_e1(
            reponses_e1, arbre=arbre, langue=langue, utilisateur=fil.utilisateur
        )
        questions = res_e1.get("questions") or []
        question = questions[0] if questions else None
        fil.reponses = {**(fil.reponses or {}), "e1": reponses_e1}
        if question is not None:
            fil.domaine = question.domaine
        fil.save(update_fields=["reponses", "domaine", "modifie_le"])
        if fil.session_diagnostic_id and question is not None:
            session = fil.session_diagnostic
            session.question = question
            session.domaine = question.domaine
            session.statut = SessionDiagnostic.STATUT_ORIENTE
            session.save(
                update_fields=["question", "domaine", "statut", "modifie_le"]
            )
        lignes = [_gabarit(etape, langue)]
        if question is not None:
            contenu = contenu_parcours(question, langue=langue)
            pieces = contenu.get("pieces") or []
            if pieces:
                lignes.append(" | ".join(str(p) for p in pieces[:3]))
        corps = _assembler("\n".join(lignes))
        resultat["resultat_e1"] = res_e1
        etape_suivante = FilWhatsAppGuide.ETAPE_RAPPEL_DELAI

    elif etape == FilWhatsAppGuide.ETAPE_RAPPEL_DELAI:
        detail_txt = _formater_rappel_delai(detail_delai, langue)
        corps = _assembler(_gabarit(etape, langue).format(detail=detail_txt))
        resultat["delai"] = detail_txt
        etape_suivante = FilWhatsAppGuide.ETAPE_ALERTE_PUBLIEE

    elif etape == FilWhatsAppGuide.ETAPE_ALERTE_PUBLIEE:
        ctx = alerte_ctx or {
            "nom_domaine": fil.domaine.nom if fil.domaine_id else "Mizane",
            "nature_changement": "modifie",
            "articles_touches": [],
            "url_texte_officiel": "",
            "url_avant_apres": "",
        }
        titres, corps_par_langue = construire_libelles_4_langues(**ctx)
        titre = titres.get(langue) or titres.get(LANGUE_FR, "")
        corps_alerte = corps_par_langue.get(langue) or corps_par_langue.get(
            LANGUE_FR, ""
        )
        gabarit = _gabarit(etape, langue)
        corps = gabarit.format(titre=titre, corps=corps_alerte)
        resultat["alerte"] = {"titres": titres, "corps": corps_par_langue}
        etape_suivante = FilWhatsAppGuide.ETAPE_PAIEMENT_ESPECES

    elif etape == FilWhatsAppGuide.ETAPE_PAIEMENT_ESPECES:
        formule = resoudre_type_abonnement_especes(
            type_abonnement or _reponse_normalisee(entree) or None
        )
        paiement = initier_paiement(fil.utilisateur, formule, MOYEN_ESPECES)
        code = (paiement or {}).get("code_reference_agent") or ""
        corps = _assembler(_gabarit(etape, langue).format(code=code))
        resultat["paiement"] = paiement
        etape_suivante = None

    else:
        corps = _texte_propre(_gabarit(FilWhatsAppGuide.ETAPE_ACCUEIL_LANGUE, langue))
        etape_suivante = FilWhatsAppGuide.ETAPE_ORIENTATION_E1

    succes, erreur = passerelle.envoyer(destinataire, corps)
    _enregistrer_trace(fil, etape, destinataire, corps, succes, erreur)
    resultat.update(
        {"message": corps, "succes": succes, "erreur": erreur, "langue": langue}
    )

    if etape_suivante:
        _passer_a_etape(fil, etape_suivante)
        resultat["etape_suivante"] = etape_suivante
    else:
        fil.statut = FilWhatsAppGuide.STATUT_TERMINE
        fil.save(update_fields=["statut", "modifie_le"])
        resultat["etape_suivante"] = None
    return resultat


# ---------------------------------------------------------------------------
# Parcours complet en simulation (verification de bout en bout)
# ---------------------------------------------------------------------------


def executer_parcours_complet_simulation(
    *,
    utilisateur,
    passerelle,
    choix_langue="dar",
    arbre=None,
    reponses_e1=None,
    detail_delai=None,
    alerte_ctx=None,
    type_abonnement=None,
):
    """Execute les 5 etapes du parcours guide en mode simulation."""
    fil = obtenir_ou_reprendre_fil(utilisateur)

    etape_1 = traiter_etape_whatsapp(fil, choix_langue, passerelle)
    entree_e1 = reponses_e1 if reponses_e1 is not None else "1"
    etape_2 = traiter_etape_whatsapp(fil, entree_e1, passerelle, arbre=arbre)
    etape_3 = traiter_etape_whatsapp(fil, "", passerelle, detail_delai=detail_delai)
    etape_4 = traiter_etape_whatsapp(fil, "", passerelle, alerte_ctx=alerte_ctx)
    formule = resoudre_type_abonnement_especes(type_abonnement)
    etape_5 = traiter_etape_whatsapp(
        fil, formule, passerelle, type_abonnement=formule
    )

    enregistrer_evenement_journal(
        evenement=EVENEMENT_WHATSAPP_SIMULE,
        acteur=utilisateur,
        details={
            "fil_id": fil.pk,
            "langue": fil.langue,
            "mode": "simulation",
            "horodate_reference": timezone.now().isoformat(),
            "code_especes": (etape_5.get("paiement") or {}).get(
                "code_reference_agent"
            ),
        },
    )

    return {
        "fil": fil,
        "etapes": [etape_1, etape_2, etape_3, etape_4, etape_5],
        "paiement": etape_5.get("paiement"),
        "alerte": etape_4.get("alerte"),
        "resultat_e1": etape_2.get("resultat_e1"),
    }
