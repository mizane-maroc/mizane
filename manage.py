#!/usr/bin/env python
"""Utilitaire de gestion Django de la plateforme Mizane."""
import os
import sys


def main():
    """Point d'entree de la commande manage.py."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings_dev")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Django n'est pas installe ou l'environnement virtuel "
            "n'est pas active. Voir README.md, section installation."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
