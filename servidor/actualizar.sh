#!/usr/bin/env bash
# Pone al dia el portatil. Se puede repetir sin problema. En Ubuntu:
#   curl -fsSL https://raw.githubusercontent.com/alain2014/julenflix-tv/master/servidor/actualizar.sh | bash
set -euo pipefail

RAMA=${RAMA:-master}
JELLYFIN=${JELLYFIN_URL:-http://localhost:8096}
cd ~/jellyfin

echo "1/3 ordenar.py"
curl -fsSL -o ordenar.py.nuevo "https://raw.githubusercontent.com/alain2014/julenflix-tv/$RAMA/servidor/ordenar.py"
python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' ordenar.py.nuevo
if [ -f ordenar.py ]; then cp -p ordenar.py "ordenar.py.bak-$(date +%Y%m%d-%H%M%S)"; fi
mv ordenar.py.nuevo ordenar.py

echo "2/3 Jellyfin deja de escanear por su cuenta: lo pide ordenar.py cuando AllDebrid responde"
AUT="Authorization: MediaBrowser Token=\"$(cat .jellyfin_api_key)\""
TAREA=$(curl -fsS -H "$AUT" "$JELLYFIN/ScheduledTasks" |
  python3 -c 'import json, sys; print(next(t["Id"] for t in json.load(sys.stdin) if t["Key"] == "RefreshLibrary"))')
curl -fsS -X POST -H "$AUT" -H "Content-Type: application/json" -d '[]' "$JELLYFIN/ScheduledTasks/$TAREA/Triggers"

echo "3/3 rclone vuelve a intentarlo siempre si se cae (puede pedir tu clave de Ubuntu)"
sudo mkdir -p /etc/systemd/system/rclone-alldebrid.service.d
sudo tee /etc/systemd/system/rclone-alldebrid.service.d/reintentos.conf > /dev/null <<'EOF'
[Unit]
StartLimitIntervalSec=0

[Service]
ExecStartPre=-+/bin/fusermount3 -uz /mnt/alldebrid
Restart=always
RestartSec=5
EOF
sudo systemctl daemon-reload

docker inspect jellyfin > /dev/null || echo "OJO: tu usuario no puede usar docker, asi que ordenar.py no podra reiniciar Jellyfin"
python3 ordenar.py
echo "Listo."
