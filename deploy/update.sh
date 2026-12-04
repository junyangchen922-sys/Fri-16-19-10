#!/usr/bin/env bash
set -Eeuo pipefail
umask 022
[[ $EUID -eq 0 ]] || { echo 'Run with sudo.' >&2; exit 1; }
[[ $# -eq 1 ]] || { echo 'Usage: sudo bash deploy/update.sh SOURCE_DIR' >&2; exit 1; }
source_dir=$(realpath "$1")
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ -f /etc/secondstory/runtime.env && -f "$source_dir/frontend/dist/index.html" ]] || { echo 'Run bootstrap first and supply a production frontend build.' >&2; exit 1; }
[[ -f "$source_dir/frontend/dist/deployment-build.json" ]] || { echo 'Missing build marker. Run deploy/build-frontend.ps1 or build-frontend.sh first.' >&2; exit 1; }
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["apiBase"]=="/api/v1", "Frontend must use same-origin /api/v1"' "$source_dir/frontend/dist/deployment-build.json"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
release=$(mktemp -d "/srv/secondstory/releases/${stamp}-XXXXXX")
chmod 0755 "$release"
# Never copy workstation secrets, uploaded data, Git credentials or virtualenvs.
rsync -a --safe-links --exclude='.git/' --exclude='.env*' --exclude='.venv/' --exclude='venv/' \
    --exclude='node_modules/' --exclude='__pycache__/' --exclude='.pytest_cache/' --exclude='*.log' \
    --exclude='*.pem' --exclude='*.key' --exclude='backend/media/' --exclude='backend/staticfiles/' \
    --exclude='*.sqlite3' --exclude='coverage/' --exclude='.coverage*' "$source_dir/" "$release/"
chown -R root:root "$release"
chmod -R go-w "$release"
[[ -d "$release/deploy" ]] || { echo 'Deployment source must include deploy/.' >&2; exit 1; }
# Preserve a database backup before schema changes. Existing media is never deleted.
umask 077
backup="/var/backups/secondstory/${stamp}.dump"
runuser -u postgres -- pg_dump -Fc secondstory > "$backup"
umask 022
previous=$(readlink -f /srv/secondstory/current || true)
systemctl stop secondstory@1 secondstory@2 2>/dev/null || true
echo "Services stopped for migration; database backup: $backup"
echo 'If dependency installation or migration fails, services remain stopped. Inspect logs before restoring anything.'
/srv/secondstory/venv/bin/python -m pip install -r "$release/backend/requirements-production.txt"
/srv/secondstory/venv/bin/python "$script_dir/environment.py" manage runtime "$release" check --deploy
/srv/secondstory/venv/bin/python "$script_dir/environment.py" manage migration "$release" migrate --noinput
/srv/secondstory/venv/bin/python "$script_dir/database.py" grants
/srv/secondstory/venv/bin/python "$script_dir/environment.py" manage migration "$release" collectstatic --noinput
# Categories are required by the listing form. This creates labels, never users/passwords.
/srv/secondstory/venv/bin/python "$script_dir/environment.py" manage migration "$release" shell -c \
    'from marketplace.models import Category; [Category.objects.get_or_create(category_name=n) for n in ("Books", "Clothing", "Electronics", "Furniture", "Sports")]'
chmod -R a+rX /var/lib/secondstory/static
[[ -z "$previous" ]] || printf '%s\n' "$previous" > /var/backups/secondstory/previous-release.txt
ln -sfn "$release" /srv/secondstory/current.next
mv -Tf /srv/secondstory/current.next /srv/secondstory/current
install -m 0644 "$release/deploy/secondstory@.service" /etc/systemd/system/secondstory@.service
systemctl daemon-reload
systemctl enable --now secondstory@1 secondstory@2
for unit in secondstory@1 secondstory@2; do systemctl is-active --quiet "$unit"; done
nginx -t
systemctl reload nginx
echo "Installed release: $release"
echo 'Now verify HTTPS login, uploads, orders, moderation and five concurrent accounts.'
