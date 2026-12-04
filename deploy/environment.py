#!/usr/bin/env python3
"""Root-only deployment configuration. Never print secret values."""
import argparse
import ipaddress
import os
from pathlib import Path
import re
import secrets
import sys

CONFIG = Path('/etc/secondstory')


def validate_host(host):
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if len(host) > 253 or not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', host):
            raise ValueError('Use a hostname without scheme, port, path or spaces.')
        if '.' not in host or any(not label or len(label) > 63 for label in host.split('.')):
            raise ValueError('Use a fully qualified hostname.')
    else:
        if ip.version != 4 or not ip.is_global:
            raise ValueError('This deployment recipe requires a public IPv4 address or DNS name.')
    return host.lower()


def read_env(path):
    values = {}
    for line in Path(path).read_text().splitlines():
        if line and not line.startswith('#'):
            key, value = line.split('=', 1)
            values[key] = value
    return values


def write_env(path, values):
    # Generated values contain no shell syntax; the file is not sourced as shell code.
    data = ''.join(f'{key}={value}\n' for key, value in values.items())
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        stream.write(data)


def initialise(host):
    from cryptography.fernet import Fernet
    host = validate_host(host)
    CONFIG.mkdir(mode=0o700, exist_ok=True)
    os.chown(CONFIG, 0, 0)
    os.chmod(CONFIG, 0o700)
    runtime = CONFIG / 'runtime.env'
    migration = CONFIG / 'migration.env'
    if runtime.exists() or migration.exists():
        if not (runtime.exists() and migration.exists()):
            raise RuntimeError('Incomplete existing configuration: recover both secret files; do not regenerate keys.')
        if read_env(runtime)['DJANGO_ALLOWED_HOSTS'] != host:
            raise RuntimeError('Host changed. Update both env files and obtain the matching certificate deliberately.')
        for path in (runtime, migration):
            os.chown(path, 0, 0)
            os.chmod(path, 0o600)
        print('Existing deployment secrets preserved.')
        return
    common = {
        'DJANGO_SETTINGS_MODULE': 'config.settings_production',
        'DJANGO_DEBUG': 'false',
        'DJANGO_SECRET_KEY': secrets.token_urlsafe(64),
        'MFA_ENCRYPTION_KEY': Fernet.generate_key().decode(),
        'DJANGO_ALLOWED_HOSTS': host,
        'CSRF_TRUSTED_ORIGINS': f'https://{host}',
        'CORS_ALLOWED_ORIGINS': '',
        'POSTGRES_DB': 'secondstory',
        'POSTGRES_HOST': '127.0.0.1',
        'POSTGRES_PORT': '5432',
        'POSTGRES_SSLMODE': 'disable',
        'DJANGO_STATIC_ROOT': '/var/lib/secondstory/static',
        'DJANGO_MEDIA_ROOT': '/var/lib/secondstory/media',
        'PYTHONDONTWRITEBYTECODE': '1',
    }
    write_env(runtime, dict(common, POSTGRES_USER='secondstory_app', POSTGRES_PASSWORD=secrets.token_urlsafe(48)))
    write_env(migration, dict(common, POSTGRES_USER='secondstory_owner', POSTGRES_PASSWORD=secrets.token_urlsafe(48)))
    print('Production secrets generated into root-only files; values are not logged.')


def manage(identity, release, arguments):
    env = os.environ.copy()
    for name in ('DATABASE_URL', 'DJANGO_SETTINGS_MODULE'):
        env.pop(name, None)
    env.update(read_env(CONFIG / f'{identity}.env'))
    backend = Path(release).resolve() / 'backend'
    os.chdir(backend)
    python = '/srv/secondstory/venv/bin/python'
    os.execve(python, [python, str(backend / 'manage.py'), *arguments], env)


def main():
    if os.geteuid() != 0:
        raise SystemExit('Run this helper with sudo; secret files must remain root-only.')
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init').add_argument('host')
    command = sub.add_parser('manage')
    command.add_argument('identity', choices=['runtime', 'migration'])
    command.add_argument('release')
    command.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.command == 'init':
        initialise(args.host)
    else:
        manage(args.identity, args.release, args.arguments)


if __name__ == '__main__':
    main()
