#!/usr/bin/env bash
set -Eeuo pipefail
umask 022
[[ $EUID -eq 0 ]] || { echo 'Run with sudo.' >&2; exit 1; }
[[ $# -ge 1 && $# -le 2 ]] || { echo 'Usage: sudo bash deploy/enable-https.sh PUBLIC_HOST [CONTACT_EMAIL]' >&2; exit 1; }
public_host=$1
contact_email=${2:-}
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python3 - "$script_dir" "$public_host" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from environment import CONFIG, read_env, validate_host
host = validate_host(sys.argv[2])
if read_env(CONFIG / 'runtime.env')['DJANGO_ALLOWED_HOSTS'] != host:
    raise SystemExit('Certificate host must match configured production host.')
PY
[[ -x /opt/secondstory-certbot/bin/python ]] || python3 -m venv /opt/secondstory-certbot
/opt/secondstory-certbot/bin/python -m pip install --upgrade 'certbot>=5.4,<7'
certbot_args=(certonly --non-interactive --agree-tos --cert-name secondstory
    --webroot --webroot-path /var/lib/secondstory/acme --preferred-challenges http)
if [[ -n "$contact_email" ]]; then
    certbot_args+=(--email "$contact_email")
else
    certbot_args+=(--register-unsafely-without-email)
    echo 'No contact email supplied; check certificate renewal monitoring regularly.'
fi
if python3 -c 'import ipaddress,sys; ipaddress.ip_address(sys.argv[1])' "$public_host" 2>/dev/null; then
    certbot_args+=(--ip-address "$public_host" --preferred-profile shortlived)
else
    certbot_args+=(-d "$public_host")
fi
nginx -t
systemctl is-active --quiet nginx
/opt/secondstory-certbot/bin/certbot "${certbot_args[@]}"

# Keep the previous valid configuration until nginx validates the TLS candidate.
config=/etc/nginx/sites-available/secondstory
cp -p "$config" "$config.before-tls"
python3 - "$script_dir/nginx.conf.template" "$public_host" "$config" <<'PY'
from pathlib import Path
import sys
template, host, destination = sys.argv[1:]
Path(destination).write_text(Path(template).read_text().replace('__HOST__', host))
PY
if ! nginx -t; then
    cp -p "$config.before-tls" "$config"
    echo 'TLS configuration rejected; previous Nginx configuration restored.' >&2
    exit 1
fi
systemctl reload nginx
install -d -m 0755 /etc/letsencrypt/renewal-hooks/deploy
cat > /etc/letsencrypt/renewal-hooks/deploy/secondstory-nginx <<'HOOK'
#!/bin/sh
set -eu
/usr/sbin/nginx -t
/usr/bin/systemctl reload nginx
HOOK
chmod 0755 /etc/letsencrypt/renewal-hooks/deploy/secondstory-nginx
install -m 0644 "$script_dir/secondstory-cert-renew.service" /etc/systemd/system/secondstory-cert-renew.service
install -m 0644 "$script_dir/secondstory-cert-renew.timer" /etc/systemd/system/secondstory-cert-renew.timer
systemctl daemon-reload
systemctl enable --now secondstory-cert-renew.timer
curl --fail --silent --show-error --output /dev/null "https://$public_host/login"
echo "Trusted HTTPS configured: https://$public_host"
echo 'Check certbot renew --dry-run and reboot recovery before marking.'
