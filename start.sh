#!/usr/bin/env bash
set -o errexit
python manage.py migrate --noinput --settings=config.settings_prod
python charger_donnees.py
exec gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --timeout 120
