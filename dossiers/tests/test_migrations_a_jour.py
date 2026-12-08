"""Tests etat des migrations.

Cause (8 decembre 2026) : le journal Render signalait des
modeles de l'application "dossiers" avec des changements non
refletes dans une migration, alors que le service demarrait.
La cause etait un simple changement de libelle d'affichage
du choix "pret" ("Pret" -> "Prêt", accents remis, lot B5 du
7 decembre 2026), sans changement de schema. La migration
0012 couvre ce changement. Ce test echoue tant qu'une
migration manque : il empeche qu'un nouvel avertissement
de ce type parte en production sans migration.
"""
from django.core.management import call_command
from django.test import TestCase


class MigrationsAJourTests(TestCase):
    def test_aucune_migration_manquante(self):
        call_command("makemigrations", "--check", "--dry-run")
