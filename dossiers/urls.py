"""URLs de l'application dossiers : bordereau et bundle PDF
(lot 3, section 4.8)."""
from django.urls import path

from dossiers import views
from dossiers import views_cockpit_i4
from dossiers import views_f0_i1
from dossiers import views_f8
from dossiers import views_intake_vocal
from dossiers import views_pack_audience_i5
from dossiers import views_pacte
from dossiers import views_passeport
from dossiers import views_passeport_page
from dossiers import views_controleur
from dossiers import views_pack_heritier, views_passeport_preuves_page
from dossiers import views_qr_i3
from dossiers import views_agenda_messagerie

app_name = "dossiers"

urlpatterns = [
    path(
        "depot-f0/",
        views_f0_i1.page_depot_f0,
        name="page_depot_f0",
    ),
    path(
        "intake-vocal/",
        views_intake_vocal.page_intake_vocal,
        name="page_intake_vocal",
    ),
    path(
        "controleur/",
        views_controleur.page_controleur_citoyen,
        name="page_controleur_citoyen",
    ),
    path(
        "controleur-avocat/",
        views_controleur.page_controleur_avocat,
        name="page_controleur_avocat",
    ),
    path(
        "qr/verifier/",
        views_qr_i3.page_publique_qr_bo,
        name="page_publique_qr_bo",
    ),
    path(
        "cockpit-avocat/",
        views_cockpit_i4.page_cockpit_avocat_f3,
        name="page_cockpit_avocat_f3",
    ),
    path(
        "cockpit-avocat/export-dossiers.csv",
        views_cockpit_i4.export_dossiers_palier3,
        name="export_dossiers_palier3",
    ),
    path(
        "cockpit-avocat/export-calendrier.ics",
        views_cockpit_i4.export_calendrier_palier3,
        name="export_calendrier_palier3",
    ),
    path(
        "<int:dossier_id>/pack-audience/",
        views_pack_audience_i5.page_dossier_pack_audience_f4,
        name="page_dossier_pack_audience_f4",
    ),
    path(
        "api/<int:dossier_id>/bordereau/",
        views.api_bordereau_dossier,
        name="api_bordereau_dossier",
    ),
    path(
        "api/<int:dossier_id>/bundle/",
        views.api_telecharger_bundle_pdf,
        name="api_telecharger_bundle_pdf",
    ),
    path(
        "pacte/<int:question_id>/",
        views_pacte.fiche_pacte,
        name="fiche_pacte",
    ),
    path(
        "passeport/",
        views_passeport_page.page_passeport,
        name="page_passeport",
    ),
    path(
        "pack-heritier/",
        views_pack_heritier.page_pack_heritier,
        name="page_pack_heritier",
    ),
    path(
        "passeport/export/",
        views_pack_heritier.export_passeport,
        name="export_passeport",
    ),
    path(
        "reception-mre/",
        views_pack_heritier.page_reception_mre,
        name="page_reception_mre",
    ),
    path(
        "reception-mre/<int:dossier_id>/",
        views_pack_heritier.page_reception_mre_detail,
        name="page_reception_mre_detail",
    ),
    path(
        "passeport-preuves/",
        views_passeport_preuves_page.page_passeport_preuves,
        name="page_passeport_preuves",
    ),
]

urlpatterns += [
    path(
        "api/f8/transmettre/",
        views_f8.api_transmettre_f8,
        name="api_transmettre_f8",
    ),
    path(
        "api/f8/dossier/<int:dossier_id>/",
        views_f8.api_voir_dossier_f8,
        name="api_voir_dossier_f8",
    ),
    path(
        "api/f8/accepter/",
        views_f8.api_accepter_f8,
        name="api_accepter_f8",
    ),
    path(
        "api/f8/refuser/",
        views_f8.api_refuser_f8,
        name="api_refuser_f8",
    ),
    path(
        "api/passeport/brouillon/",
        views_passeport.api_passeport_brouillon,
        name="api_passeport_brouillon",
    ),
    path(
        "api/passeport/pret/",
        views_passeport.api_passeport_pret,
        name="api_passeport_pret",
    ),
    path(
        "api/passeport/transmettre/",
        views_passeport.api_passeport_transmettre,
        name="api_passeport_transmettre",
    ),
    path(
        "api/passeport/preparer-dossier/",
        views_passeport.api_passeport_preparer_dossier,
        name="api_passeport_preparer_dossier",
    ),
    path(
        "api/passeport/succession/",
        views_passeport.api_passeport_calcul_succession,
        name="api_passeport_calcul_succession",
    ),
]

urlpatterns += [
    # Agenda et messagerie interne (etape 1, 15 decembre 2026).
    path(
        "agenda/",
        views_agenda_messagerie.page_agenda,
        name="page_agenda",
    ),
    path(
        "agenda/rendez-vous/<int:dossier_id>/proposer/",
        views_agenda_messagerie.proposer_rendez_vous_vue,
        name="proposer_rendez_vous",
    ),
    path(
        "agenda/rendez-vous/<int:rendez_vous_id>/confirmer/",
        views_agenda_messagerie.confirmer_rendez_vous_vue,
        name="confirmer_rendez_vous",
    ),
    path(
        "agenda/rendez-vous/<int:rendez_vous_id>/annuler/",
        views_agenda_messagerie.annuler_rendez_vous_vue,
        name="annuler_rendez_vous",
    ),
    path(
        "mes-rendez-vous/",
        views_agenda_messagerie.page_mes_rendez_vous,
        name="page_mes_rendez_vous",
    ),
    path(
        "conversations/",
        views_agenda_messagerie.page_conversations,
        name="page_conversations",
    ),
    path(
        "<int:dossier_id>/conversation/",
        views_agenda_messagerie.page_conversation,
        name="page_conversation",
    ),
    path(
        "api/conversation/<int:dossier_id>/envoyer/",
        views_agenda_messagerie.api_envoyer_message,
        name="api_envoyer_message",
    ),
    path(
        "api/conversation/<int:dossier_id>/marquer-lu/",
        views_agenda_messagerie.api_marquer_lu,
        name="api_marquer_lu",
    ),
    path(
        "api/conversation/<int:dossier_id>/cloturer/",
        views_agenda_messagerie.api_cloturer_conversation,
        name="api_cloturer_conversation",
    ),
    path(
        "api/conversation/<int:dossier_id>/signaler/",
        views_agenda_messagerie.api_signaler_conversation,
        name="api_signaler_conversation",
    ),
]
