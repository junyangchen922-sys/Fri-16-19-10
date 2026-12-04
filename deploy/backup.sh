#!/usr/bin/env bash
set -Eeuo pipefail
[[ $EUID -eq 0 ]] || { echo 'Run with sudo.' >&2; exit 1; }
umask 077
install -d -m 0700 /var/backups/secondstory
target=$(mktemp -d "/var/backups/secondstory/$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
runuser -u postgres -- pg_dump -Fc secondstory > "$target/database.dump"
tar -C /var/lib/secondstory -czf "$target/media.tar.gz" media
tar -C /etc -czf "$target/production-secrets.tar.gz" secondstory
readlink -f /srv/secondstory/current > "$target/release.txt"
echo "Root-only backup stored at $target"
echo 'Copy it to protected storage outside this instance; it contains secrets and user data.'
echo 'A database and media backup taken during writes is not an atomic snapshot; use a maintenance window when strict consistency is required.'
