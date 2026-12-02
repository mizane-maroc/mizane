"""Mentions legales, premier pas avocat, radar de delais, checklist MRE."""
from django.http import HttpResponse
from django.shortcuts import render

from alertes.services_h5 import construire_radar_delais_croises_h5, exporter_radar_ics_h5
from dossiers.models import DossierF8
from parcours.models import Parcours
from parcours.services_e3 import construire_premier_pas_avocat_e3

CHECKLISTS = {
    "france": ["Passeport marocain", "Carte de séjour", "Acte de naissance", "Livret de famille", "Justificatif de domicile"],
    "espagne": ["Passeport marocain", "Carte de résidence", "Acte de naissance", "Certificat d'empadronamiento"],
    "belgique": ["Passeport marocain", "Carte de séjour", "Acte de naissance", "Composition de ménage"],
    "canada": ["Passeport marocain", "Permis de séjour", "Acte de naissance", "Preuve d'adresse"],
}

CHECKLIST_CONSULAT_PROCURATION = [
    "Vérifier l'immatriculation et le rendez-vous auprès du consulat compétent.",
    "Préparer les pièces d'identité du mandant et du mandataire.",
    "Écrire le périmètre exact de la procuration : acte visé, durée et limites.",
    "Faire vérifier la forme de la procuration par le consulat, le notaire ou l'avocat avant signature.",
    "Ne signer aucune wakala automatique : Mizane prépare seulement la checklist de vérification.",
]


def page_mentions_legales(request):
    return render(request, "parcours/mentions_legales.html", {})


def page_premier_pas(request):
    parcours_liste = []
    synthese = None
    if request.user.is_authenticated:
        parcours_qs = Parcours.objects.filter(utilisateur=request.user).order_by("-cree_le")
        parcours_liste = parcours_qs[:10]
        parcours_id = request.GET.get("parcours")
        if parcours_id:
            parcours = parcours_qs.filter(id=parcours_id).first()
            if parcours is not None:
                synthese = construire_premier_pas_avocat_e3(parcours)
    return render(request, "parcours/premier_pas.html", {"parcours_liste": parcours_liste, "synthese": synthese})


def page_radar_delais(request):
    dossiers = []
    radar = None
    if request.user.is_authenticated:
        dossiers_qs = DossierF8.objects.filter(citoyen__utilisateur=request.user).order_by("-cree_le")
        dossiers = dossiers_qs[:10]
        dossier_id = request.GET.get("dossier")
        if dossier_id:
            dossier = dossiers_qs.filter(id=dossier_id).first()
            if dossier is not None:
                radar = construire_radar_delais_croises_h5(dossier)
                if request.GET.get("format") == "ics":
                    reponse = HttpResponse(exporter_radar_ics_h5(radar), content_type="text/calendar; charset=utf-8")
                    reponse["Content-Disposition"] = 'attachment; filename="radar-delais.ics"'
                    return reponse
    return render(request, "parcours/radar_delais.html", {"dossiers": dossiers, "radar": radar})


def page_checklist_mre(request):
    pays = request.GET.get("pays", "france")
    if pays not in CHECKLISTS:
        pays = "france"
    return render(request, "parcours/checklist_mre.html", {"pays": pays, "papiers": CHECKLISTS[pays], "pays_liste": CHECKLISTS.keys(), "checklist_consulat_procuration": CHECKLIST_CONSULAT_PROCURATION})
