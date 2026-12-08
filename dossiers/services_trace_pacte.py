"""Generation du Pacte avec trace apres succes (cahier des
charges, point P1.8).

Le generateur reel est dossiers.services_pacte.generer_fiche_pacte :
ce module ne le reecrit pas, il l'appelle puis enregistre une trace
uniquement quand la generation a reussi.

Ordre strict, sans trace orpheline :
1. generation du PDF par le generateur reel (ou par la fonction
   de generation fournie, pour les tests, avec les memes
   arguments et le meme retour attendu : (octets PDF, infos)) ;
2. controle que les octets du PDF ne sont pas vides ;
3. validation de l'URL BO reellement embarquee dans le PDF
   (infos["url_bo"]) comme URL officielle du Bulletin officiel
   (le validateur accepte les deux hotes officiels, sgg.gov.ma
   et www.sgg.gov.ma ; le generateur Pacte construit ses URL
   avec www.sgg.gov.ma) ;
4. calcul du SHA256 sur les octets du PDF final ;
5. creation de la trace seulement apres ces controles.

Le parcours est optionnel : la trace est liee au parcours de
l'utilisateur pour la question quand il existe, sinon elle est
enregistree sans parcours. Le telechargement d'une fiche ne cree
jamais de parcours : la vue recupere le parcours existant, elle
n'en cree pas.
"""
import hashlib

from django.core.exceptions import ValidationError

from communs.validateurs import verifier_url_bo_officielle
from comptes.models import Avocat, Citoyen, nettoyer_texte_simple
from dossiers.models import TraceGenerationPacte
from dossiers.services_pacte import generer_fiche_pacte


def _nom_citoyen_pour_utilisateur(utilisateur):
    """Nom complet du Citoyen ou de l'Avocat lie a l'utilisateur,
    ou chaine vide si aucun profil n'est lie."""
    citoyen = Citoyen.objects.filter(
        utilisateur=utilisateur
    ).first()
    if citoyen:
        return nettoyer_texte_simple(citoyen.nom_complet)
    avocat = Avocat.objects.filter(
        utilisateur=utilisateur
    ).first()
    if avocat:
        return nettoyer_texte_simple(avocat.nom_complet)
    return ""


def generer_pacte_et_tracer(
    question,
    utilisateur,
    parcours=None,
    langue="fr",
    fonction_generation=None,
    nom_citoyen=None,
    destinataire="",
):
    """Genere la fiche Pacte de la question puis enregistre sa trace.

    Renvoie (octets PDF, infos, trace). Le nom du citoyen vient
    du formulaire quand il est fourni (nom_citoyen non nul), sinon
    il est derive du profil Citoyen ou Avocat lie a l'utilisateur.
    La fonction de generation fournie recoit les memes arguments
    que generer_fiche_pacte : (question, nom_citoyen=...,
    destinataire=...).
    """
    if nom_citoyen is None:
        nom_citoyen = _nom_citoyen_pour_utilisateur(utilisateur)
    generateur = fonction_generation or generer_fiche_pacte
    pdf_octets, infos = generateur(
        question,
        nom_citoyen=nom_citoyen,
        destinataire=destinataire,
    )
    if not pdf_octets:
        raise ValueError(
            "Generation du Pacte : le PDF produit est vide."
        )
    if not isinstance(infos, dict) or not infos.get("url_bo"):
        raise ValidationError(
            "Generation du Pacte : aucune URL du Bulletin "
            "officiel dans le resultat."
        )
    url_bo_reelle = infos["url_bo"]
    verifier_url_bo_officielle(url_bo_reelle)
    sha256_pdf = hashlib.sha256(pdf_octets).hexdigest()
    trace = TraceGenerationPacte.objects.create(
        parcours=parcours,
        utilisateur=utilisateur,
        url_bo_cible=url_bo_reelle.strip()
        if isinstance(url_bo_reelle, str)
        else url_bo_reelle,
        langue=langue,
        sha256_pdf=sha256_pdf,
    )
    return pdf_octets, infos, trace
