#!/usr/bin/env bash
set -Eeuo pipefail
umask 022
[[ $EUID -eq 0 ]] || { echo 'Run with sudo.' >&2; exit 1; }
[[ $# -eq 2 ]] || { echo 'Usage: sudo bash deploy/bootstrap.sh SOURCE_DIR PUBLIC_HOST' >&2; exit 1; }
source_dir=$(realpath "$1")
public_host=$2
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ -f "$source_dir/backend/manage.py" && -f "$source_dir/frontend/dist/index.html" ]] || {
    echo 'Source must include backend/manage.py and a production frontend/dist build.' >&2; exit 1;
}
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || { echo 'This bootstrap targets Ubuntu 24.04 LTS.' >&2; exit 1; }
python3 -c 'import sys; sys.path.insert(0,sys.argv[1]); from environment import validate_host; validate_host(sys.argv[2])' "$script_dir" "$public_host"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y nginx postgresql postgresql-contrib python3-venv python3-dev build-essential libpq-dev rsync ca-certificates curl
systemctl enable --now postgresql

# Refuse to adopt an unrelated existing database or roles on a fresh bootstrap.
if [[ ! -f /etc/secondstory/runtime.env ]]; then
    occupied=$(runuser -u postgres -- psql -XAt -d postgres -c "SELECT EXISTS(SELECT FROM pg_database WHERE datname='secondstory') OR EXISTS(SELECT FROM pg_roles WHERE rolname IN ('secondstory_app','secondstory_owner'))")
    [[ $occupied == f ]] || { echo 'Existing secondstory database/roles found without managed secret files; refusing to overwrite.' >&2; exit 1; }
fi
id -u secondstory >/dev/null 2>&1 || useradd --system --home-dir /var/lib/secondstory --shell /usr/sbin/nologin secondstory
usermod -a -G www-data secondstory
install -d -m 0755 /srv/secondstory /srv/secondstory/releases /var/lib/secondstory
install -d -m 0750 -o secondstory -g www-data /var/lib/secondstory/media
install -d -m 0755 /var/lib/secondstory/static /var/lib/secondstory/acme/.well-known/acme-challenge
install -d -m 0700 /var/backups/secondstory
[[ -x /srv/secondstory/venv/bin/python ]] || python3 -m venv /srv/secondstory/venv
# A safe repeat must not modify libraries while an older worker still runs.
systemctl stop secondstory@1 secondstory@2 2>/dev/null || true
/srv/secondstory/venv/bin/python -m pip install --upgrade pip
/srv/secondstory/venv/bin/python -m pip install -r "$source_dir/backend/requirements-production.txt"
/srv/secondstory/venv/bin/python "$script_dir/environment.py" init "$public_host"
/srv/secondstory/venv/bin/python "$script_dir/database.py" provision

install -m 0644 "$script_dir/secondstory@.service" /etc/systemd/system/secondstory@.service
if [[ ! -f /etc/nginx/sites-available/secondstory ]]; then
    install -m 0644 "$script_dir/nginx-bootstrap.conf" /etc/nginx/sites-available/secondstory
fi
if [[ -L /etc/nginx/sites-enabled/default ]]; then unlink /etc/nginx/sites-enabled/default; fi
ln -sfn /etc/nginx/sites-available/secondstory /etc/nginx/sites-enabled/secondstory
nginx -t
systemctl daemon-reload
systemctl enable --now nginx
bash "$script_dir/update.sh" "$source_dir"
echo 'Application installed. Next run enable-https.sh; HTTP deliberately does not expose login.'
