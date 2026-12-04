#!/usr/bin/env python3
"""Provision a dedicated PostgreSQL database and apply explicit runtime grants."""
import argparse
import os
import pwd
from pathlib import Path

from environment import CONFIG, read_env

# This allowlist is deliberately explicit: a new model requires a reviewed grant.
GRANTS = {
    'accounts_user': 'SELECT, INSERT',
    'accounts_userprofile': 'SELECT, INSERT, UPDATE',
    'accounts_address': 'SELECT, INSERT, UPDATE, DELETE',
    'accounts_authattempt': 'SELECT, INSERT, UPDATE, DELETE',
    'accounts_mfadevice': 'SELECT, INSERT, UPDATE, DELETE',
    'accounts_user_groups': 'SELECT',
    'accounts_user_user_permissions': 'SELECT',
    'auth_group': 'SELECT',
    'auth_group_permissions': 'SELECT',
    'auth_permission': 'SELECT',
    'django_content_type': 'SELECT',
    'django_migrations': 'SELECT',
    'django_admin_log': 'SELECT, INSERT',
    'django_session': 'SELECT, INSERT, UPDATE, DELETE',
    'marketplace_category': 'SELECT',
    'marketplace_booklookupcache': 'SELECT, INSERT, UPDATE, DELETE',
    'marketplace_listing': 'SELECT, INSERT, UPDATE, DELETE',
    'marketplace_listingimage': 'SELECT, INSERT, UPDATE, DELETE',
    # Comments and favourites cascade when the seller deletes an unordered listing.
    'interactions_comment': 'SELECT, INSERT, UPDATE, DELETE',
    'interactions_favourite': 'SELECT, INSERT, DELETE',
    'uploads_mediafile': 'SELECT, INSERT, UPDATE, DELETE',
    'orders_order': 'SELECT, INSERT, UPDATE',
    'orders_orderevent': 'SELECT, INSERT',
    'orders_orderreview': 'SELECT, INSERT',
    'moderation_moderationevent': 'SELECT, INSERT',
}


def become_postgres():
    account = pwd.getpwnam('postgres')
    os.setgroups([])
    os.setgid(account.pw_gid)
    os.setuid(account.pw_uid)


def provision(runtime, owner):
    import psycopg2
    from psycopg2 import sql
    connection = psycopg2.connect(dbname='postgres', user='postgres')
    connection.autocommit = True
    try:
        with connection.cursor() as cursor:
            for values in (owner, runtime):
                role = values['POSTGRES_USER']
                cursor.execute('SELECT 1 FROM pg_roles WHERE rolname=%s', [role])
                if not cursor.fetchone():
                    cursor.execute(sql.SQL('CREATE ROLE {} LOGIN').format(sql.Identifier(role)))
                cursor.execute(sql.SQL('ALTER ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %s').format(sql.Identifier(role)), [values['POSTGRES_PASSWORD']])
            cursor.execute('SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=%s', [runtime['POSTGRES_DB']])
            existing = cursor.fetchone()
            if existing and existing[0] != owner['POSTGRES_USER']:
                raise RuntimeError('Existing database has a different owner; refusing to take it over.')
            if not existing:
                cursor.execute(sql.SQL('CREATE DATABASE {} OWNER {}').format(sql.Identifier(runtime['POSTGRES_DB']), sql.Identifier(owner['POSTGRES_USER'])))
    finally:
        connection.close()
    with psycopg2.connect(dbname=runtime['POSTGRES_DB'], user='postgres') as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql.SQL('ALTER SCHEMA public OWNER TO {}').format(sql.Identifier(owner['POSTGRES_USER'])))
            cursor.execute('REVOKE ALL ON SCHEMA public FROM PUBLIC')
            cursor.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(runtime['POSTGRES_DB'])))
            cursor.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(runtime['POSTGRES_DB']), sql.Identifier(runtime['POSTGRES_USER'])))
            cursor.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(sql.Identifier(runtime['POSTGRES_USER'])))
            # Runtime cannot acquire the table owner's implicit ALTER/DROP rights.
            cursor.execute(sql.SQL('REVOKE {} FROM {}').format(sql.Identifier(owner['POSTGRES_USER']), sql.Identifier(runtime['POSTGRES_USER'])))
    print('Dedicated database and separate migration/runtime identities ready.')


def grants(runtime):
    import psycopg2
    from psycopg2 import sql
    role = sql.Identifier(runtime['POSTGRES_USER'])
    with psycopg2.connect(dbname=runtime['POSTGRES_DB'], user='postgres') as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")
            tables = {row[0] for row in cursor.fetchall()}
            unknown = tables - GRANTS.keys()
            if unknown:
                raise RuntimeError('Unreviewed tables require explicit permissions: ' + ', '.join(sorted(unknown)))
            cursor.execute(sql.SQL('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}').format(role))
            cursor.execute(sql.SQL('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {}').format(role))
            for table in sorted(tables):
                # Explicitly reset column permissions before applying the
                # reviewed allowlist (also covered by the table-level REVOKE).
                cursor.execute('SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s', ['public', table])
                columns = [sql.Identifier(row[0]) for row in cursor.fetchall()]
                cursor.execute(sql.SQL('REVOKE ALL PRIVILEGES ({}) ON TABLE public.{} FROM {}').format(sql.SQL(', ').join(columns), sql.Identifier(table), role))
                cursor.execute(sql.SQL('GRANT {} ON TABLE public.{} TO {}').format(sql.SQL(GRANTS[table]), sql.Identifier(table), role))
            # Public account APIs only update these columns. In particular,
            # runtime may not promote an existing user to staff/superuser.
            if 'accounts_user' in tables:
                cursor.execute(sql.SQL('GRANT UPDATE (password, last_login, email, auth_version) ON public.accounts_user TO {}').format(role))
            # Grant only sequences used by a table that runtime may insert into.
            cursor.execute("""SELECT table_name, column_name FROM information_schema.columns
                              WHERE table_schema='public' AND (column_default LIKE 'nextval(%' OR is_identity='YES')""")
            for table, column in cursor.fetchall():
                if 'INSERT' not in GRANTS[table]:
                    continue
                cursor.execute('SELECT pg_get_serial_sequence(%s, %s)', ['public.' + table, column])
                sequence = cursor.fetchone()[0]
                if sequence:
                    schema, name = sequence.split('.', 1)
                    cursor.execute(sql.SQL('GRANT USAGE ON SEQUENCE {}.{} TO {}').format(sql.Identifier(schema), sql.Identifier(name), role))
    print('Runtime grants applied; audit/order event tables are append-only for runtime.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['provision', 'grants'])
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise SystemExit('Run with sudo.')
    runtime = read_env(CONFIG / 'runtime.env')
    owner = read_env(CONFIG / 'migration.env')
    # Read secrets before dropping to the OS database administrator for peer auth.
    become_postgres()
    if args.action == 'provision':
        provision(runtime, owner)
    else:
        grants(runtime)


if __name__ == '__main__':
    main()
