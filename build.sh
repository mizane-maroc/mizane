#!/usr/bin/env bash
set -o errexit
pip install -r requirements.txt
if command -v npm >/dev/null 2>&1; then
  npm ci --ignore-scripts
  npx tailwindcss -i static/css/tailwind-input.css -o static/css/tailwind.css --minify
fi
python manage.py collectstatic --noinput --settings=config.settings_prod
