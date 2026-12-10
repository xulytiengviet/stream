#!/usr/bin/env bash
set -euo pipefail
if [ "$(id -u)" = 0 ]; then echo "Run as desktop user, not root"; exit 1; fi
root="$(cd "$(dirname "$0")/.." && pwd)"
home="$HOME/.local/share/vistream"
config="$HOME/.config/vistream"
sudo apt-get install -y python3-venv
mkdir -p "$home" "$HOME/.config/systemd/user"
install -d -m 0700 "$config"
python3 -m venv "$home/venv"
"$home/venv/bin/python" -m pip install "$root"
if [ ! -e "$config/token" ]; then
  (umask 077; "$home/venv/bin/python" -c 'import secrets; print(secrets.token_urlsafe(32))' > "$config/token")
fi
chmod 0600 "$config/token"
(umask 077; printf 'VISTREAM_TOKEN=%s\n' "$(cat "$config/token")" > "$config/service.env")
cat > "$HOME/.config/systemd/user/vistream.service" <<'EOF'
[Unit]
Description=ViStream read-only gateway for ViOS Micro
[Service]
EnvironmentFile=%h/.config/vistream/service.env
ExecStart=%h/.local/share/vistream/venv/bin/vistream serve --host 127.0.0.1 --port 8766
Restart=on-failure
NoNewPrivileges=true
UMask=0077
[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable vistream.service
systemctl --user restart vistream.service
echo "Studio: http://127.0.0.1:8766/studio/"
echo "View token privately: cat ~/.config/vistream/token"
