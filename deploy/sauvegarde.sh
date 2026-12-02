#!/bin/bash
# Sauvegarde du staging Mizane : base PostgreSQL + fichiers media.
# Usage : /srv/mizane/plateforme/deploy/sauvegarde.sh
# Les sauvegardes vont dans /srv/mizane/sauvegardes, conservees 7 jours.
# Planifie par cron (voir deploy/cron-staging.txt, tous les jours a 3h).
# Ne contient aucun secret : la base est lue depuis /srv/mizane/.env.
set -euo pipefail

RACINE=/srv/mizane
DESTINATION="$RACINE/sauvegardes"
DATE=$(date +%Y-%m-%d-%H%M)
mkdir -p "$DESTINATION"

# Charge les variables d'environnement (DATABASE_URL) sans les afficher.
set -a
# shellcheck disable=SC1091
. "$RACINE/.env"
set +a

pg_dump "$DATABASE_URL" -Fc -f "$DESTINATION/mizane-$DATE.dump"
tar -czf "$DESTINATION/media-$DATE.tar.gz" -C "$RACINE/plateforme" media

# Retention : 7 jours.
find "$DESTINATION" -type f -mtime +7 -delete

echo "Sauvegarde terminee : mizane-$DATE.dump, media-$DATE.tar.gz"
