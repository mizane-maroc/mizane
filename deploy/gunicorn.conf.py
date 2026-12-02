"""Configuration Gunicorn pour le staging Mizane (Genious, VPS Maroc).

Lance par systemd (deploy/mizane.service). Ecoute en local uniquement
(127.0.0.1:8000) : Nginx recoit le trafic HTTPS et le transmet ici.
"""

bind = "127.0.0.1:8000"

# 3 processus : adapte au VPS Fall recommande (2 CPU, 4 Go de RAM).
# Chaque processus Django consomme environ 150 a 300 Mo. Ne pas
# depasser 3 sur un VPS Winter (1 CPU, 2 Go de RAM).
workers = 3
worker_class = "sync"

# Delai maximal d'une requete : la generation des bundles PDF et les
# calculs peuvent etre lents. Nginx utilise le meme delai (120 s).
timeout = 120
keepalive = 5

# Recyclage regulier des processus pour limiter la croissance memoire.
max_requests = 1000
max_requests_jitter = 50

accesslog = "/var/log/mizane/gunicorn-access.log"
errorlog = "/var/log/mizane/gunicorn-error.log"
loglevel = "info"
