"""Page intake voice note darija avec confirmation citoyenne."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from dossiers.models import NoteVocaleIntake
from dossiers.services_intake_vocal import (
    confirmer_note_vocale_intake,
    creer_dossier_f8_depuis_note_confirmee,
    creer_note_vocale_intake,
)


@require_http_methods(["GET", "POST"])
def page_intake_vocal(request):
    citoyen = getattr(request.user, "profil_citoyen", None)
    if citoyen is None:
        return render(
            request,
            "dossiers/intake_vocal.html",
            {"erreur": "Connexion citoyen requise.", "notes": []},
            status=403,
        )
    message = None
    erreur = None
    if request.method == "POST":
        try:
            action = request.POST.get("action", "")
            if action == "creer_note":
                creer_note_vocale_intake(
                    citoyen, request.POST.get("transcription_candidate", "")
                )
                message = "Transcription candidate creee. Confirme-la avant toute creation F8."
            elif action == "confirmer_note":
                note = get_object_or_404(
                    NoteVocaleIntake, id=request.POST.get("note_id"), citoyen=citoyen
                )
                confirmer_note_vocale_intake(
                    note, citoyen, request.POST.get("transcription_confirmee", "")
                )
                message = "Transcription confirmee."
            elif action == "creer_f8":
                note = get_object_or_404(
                    NoteVocaleIntake, id=request.POST.get("note_id"), citoyen=citoyen
                )
                dossier = creer_dossier_f8_depuis_note_confirmee(
                    note, citoyen, request.POST.get("ville", "")
                )
                message = f"Dossier F8 cree : {dossier.id}."
        except (PermissionDenied, ValidationError) as exc:
            erreur = str(exc)
    return render(
        request,
        "dossiers/intake_vocal.html",
        {
            "message": message,
            "erreur": erreur,
            "notes": citoyen.notes_vocales_intake.all(),
        },
    )
