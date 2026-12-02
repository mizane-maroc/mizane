"""Intake voice note darija avec confirmation citoyenne obligatoire."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from dossiers.models import DossierF8, NoteVocaleIntake


def creer_note_vocale_intake(citoyen, transcription_candidate):
    texte = (transcription_candidate or "").strip()
    if not texte:
        raise ValidationError("Transcription candidate vide.")
    return NoteVocaleIntake.objects.create(
        citoyen=citoyen,
        transcription_candidate=texte,
        statut=NoteVocaleIntake.STATUT_A_CONFIRMER,
    )


def confirmer_note_vocale_intake(note, citoyen, texte_corrige=None):
    if note.citoyen_id != citoyen.pk:
        raise PermissionDenied("Seul le citoyen proprietaire peut confirmer.")
    texte = (texte_corrige or note.transcription_candidate).strip()
    if not texte:
        raise ValidationError("Transcription confirmee vide.")
    note.transcription_confirmee = texte
    note.statut = NoteVocaleIntake.STATUT_CONFIRMEE
    note.date_confirmation = timezone.now()
    note.save(
        update_fields=[
            "transcription_confirmee",
            "statut",
            "date_confirmation",
            "modifie_le",
        ]
    )
    return note


def creer_dossier_f8_depuis_note_confirmee(note, citoyen, ville, specialite=None):
    if note.citoyen_id != citoyen.pk:
        raise PermissionDenied("Seul le citoyen proprietaire peut creer le dossier.")
    if note.statut != NoteVocaleIntake.STATUT_CONFIRMEE:
        raise ValidationError(
            "Aucune creation F8 avant confirmation de la transcription."
        )
    return DossierF8.objects.create(
        citoyen=citoyen,
        specialite=specialite,
        ville=ville,
        faits_resumes=note.transcription_confirmee,
    )
