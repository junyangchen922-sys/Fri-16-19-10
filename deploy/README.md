# A3: Deploying and Verifying Second Story on AWS EC2

This deployment runs React, Django and PostgreSQL on one Ubuntu 24.04 LTS EC2 instance. Nginx provides HTTPS, serves the frontend build, static files and media, and distributes API requests between two independent uWSGI services using round robin. Both services use the same PostgreSQL database and database-backed sessions. This distributes work between processes on one host; it does not provide high availability across EC2 instances. A failure of the server or its disk can affect both services together.

These scripts are deployment tools, not evidence that all A3 requirements have been met. Complete the practical checks at the end of this guide and record the actual configuration and results in the Canvas A3 report template. The formal A3 submission branch is `a3-deployment`; the final report records its full remote commit SHA. The EC2 deployed source remains `08d24191e3b553618f76214861fdbed0305bc32c`. These are separate version records: their Git differences are limited to Markdown documentation, with no application source, deployment script or dependency changes. All 118 files in the original release archive matched the current EC2 release in a read-only SSH comparison on 4 November 2026. Updating these submission records does not require redeployment or a merge into `main`. Do not commit keys, production environment files or test account passwords.

## 1. Prepare AWS and the Source Code

1. Start the lab in the course's **AWS Academy Learner Lab**, then use the lab's AWS button to open the console. The course module list is not the EC2 console. Deployment in one group member's account is sufficient; use only the regions and instance types permitted by the lab.
2. Create a Linux EC2 instance running Ubuntu 24.04 LTS. The course recommends approximately 1 vCPU, 1 GiB RAM and 8 GiB EBS; adjust these within the lab's permitted limits. Use encrypted EBS and monitor the remaining lab budget and disk space.
3. Allow TCP ports 80 and 443 in the security group for website visitors. Restrict TCP port 22 to your own public IP address. Do not expose ports 5432, 8000 or 5173 to the internet. Keep PostgreSQL listening locally.
4. Keep the AWS SSH private key on your own computer. Do not upload `.pem` files, personal SSH private keys or temporary AWS credentials to the server. Package the source locally and upload it with SCP so that personal Git credentials do not need to be stored on the server.
5. Configure the correct DNS record for a domain, or use the instance's public IPv4 address. Stopping and starting EC2 can change its public IP address. If it changes, update the certificate, both environment files and the Nginx hostname together. Check Learner Lab rules for Elastic IP availability and charges.

Run one of the following from the local repository root to build the frontend with the same-origin API path `/api/v1`:

```powershell
# Windows PowerShell; Node/npm must be installed locally.
.\deploy\build-frontend.ps1
```

```bash
# Linux/macOS
bash deploy/build-frontend.sh
```

Building the frontend locally avoids running out of memory during an npm build on a small EC2 instance. The uploaded source directory must include `backend/`, `deploy/` and `frontend/dist/`, including `deployment-build.json`. Exclude `.git`, `.env*`, virtual environments, `node_modules`, local databases, `backend/media`, private keys and logs from the archive. **Do not upload the entire local project folder without applying these exclusions.** Do not directly import a local account database containing publicly known demonstration passwords.

## 2. Install for the First Time

In the following example, `/tmp/secondstory-source` is the source directory that has already been safely extracted on the server. `PUBLIC_HOST` is the actual public IPv4 address or domain name, without `https://`, a port or a path. Replace the placeholder before running the command.

```bash
sudo bash /tmp/secondstory-source/deploy/bootstrap.sh /tmp/secondstory-source PUBLIC_HOST
```

The script installs Ubuntu packages and Python dependencies, creates the non-login Linux service user `secondstory`, creates two database identities and persistent directories, applies database migrations, creates five product categories and starts both uWSGI services. It does not create accounts with default passwords, reset an existing database or delete media. If it finds a database or role with the same name that this deployment does not manage, it stops to avoid overwriting an unrelated installation.

Deployment layout:

| Path | Purpose |
| --- | --- |
| `/srv/secondstory/current` | Link to the active code release; root owns the code, and the service cannot modify it |
| `/srv/secondstory/releases/` | Uploaded code releases |
| `/srv/secondstory/venv` | Linux Python environment |
| `/etc/secondstory/runtime.env` | Production service configuration, owned by root with mode 0600 |
| `/etc/secondstory/migration.env` | Database migration identity, owned by root with mode 0600 and not supplied to the web service |
| `/var/lib/secondstory/media` | User uploads, preserved during updates |
| `/var/lib/secondstory/static` | Output from `collectstatic` |
| `/var/backups/secondstory` | Backup directory accessible only to root |
| `/run/secondstory-1/uwsgi.sock`, `/run/secondstory-2/uwsgi.sock` | Backend sockets accessible only to Nginx on the same host |

Python randomly generates `DJANGO_SECRET_KEY`, `MFA_ENCRYPTION_KEY` and both database passwords during the first installation. Their values do not appear in command arguments or output. Subsequent runs preserve them. In particular, do not casually regenerate the MFA encryption key: existing authenticator secrets would become unreadable. Production settings do not load the development `.env` file.

## 3. Enable Trusted HTTPS

The initial HTTP site serves only ACME validation files and returns 503 for other requests. The login page is temporarily unavailable at this stage to avoid sending passwords over HTTP.

```bash
sudo bash /srv/secondstory/current/deploy/enable-https.sh PUBLIC_HOST CONTACT_EMAIL
```

The contact email is optional, but certificate renewal must still be monitored. The script uses a separate Certbot environment and webroot validation to obtain a certificate. It enables the complete HTTPS Nginx site only after the certificate has been issued. HTTP requests are then redirected to HTTPS. A domain must already point to EC2, and ports 80 and 443 must be reachable from the internet.

For an IP address, the script requires a Certbot version that supports IP webroot validation, at least version 5.4, and requests a `shortlived` certificate. This certificate lasts approximately six days, so automatic renewal must remain operational. See the [official Let's Encrypt announcement](https://letsencrypt.org/2026/03/11/shorter-certs-certbot). The deployment does not substitute a self-signed certificate that browsers would not trust.

```bash
sudo /opt/secondstory-certbot/bin/certbot certificates
sudo /opt/secondstory-certbot/bin/certbot renew --dry-run --cert-name secondstory
systemctl list-timers secondstory-cert-renew.timer
```

The renewal timer checks twice a day. Its deploy hook validates and reloads Nginx after renewal. Renewal cannot run while the lab is stopped; check the certificate's expiry date and the lab's status before the demonstration.

## 4. Database Least Privilege and Moderators

`secondstory_owner` is the migration identity and owns the database and its table structures. Only deployment and maintenance commands use this identity. `secondstory_app` is the web service identity. It is not a superuser or the owner of any application table, schema or database, and it does not inherit the owner role. It cannot create databases or roles, create tables, alter table structures or drop them. The database's `PUBLIC` TEMPORARY privilege and the schema's `PUBLIC` CREATE privilege are revoked.

Runtime privileges follow an explicit table allowlist in `database.py`, rather than applying `GRANT ALL` to every table:

- Moderation history, order events and reviews allow only SELECT and INSERT. The runtime account cannot UPDATE or DELETE these records.
- The user table permits SELECT and INSERT. UPDATE is limited to four columns: password, last login time, email and authentication version. The runtime account cannot update the staff or superuser flags of existing accounts.
- Listings, addresses, sessions and other tables receive only the operations the application needs. Deleting a listing requires cascading deletion of its comments, image associations and favourites, so those necessary delete privileges are retained.
- Categories, permission definitions and user group memberships are read-only. Grant user permissions through maintenance commands.
- Deployment stops if a new model introduces a table whose privileges have not been reviewed. Review its purpose before adding the minimum required privileges. Permissions are reapplied after `migrate`.

First register an ordinary account with a strong password through the HTTPS website. Then grant content moderation permission with the following command. `USERNAME` is the username, not the password:

```bash
sudo /srv/secondstory/venv/bin/python /srv/secondstory/current/deploy/environment.py \
  manage migration /srv/secondstory/current set_content_moderator USERNAME
```

This user can access the custom `/management` interface. Django's developer `/admin/` interface returns 404 on the public site. Role administration is not exposed through a public administration interface with unrestricted database privileges. Do not run demonstration data commands that create weak passwords. Maintenance tools are not public APIs; they require sudo access on the server.

The course requires a database terminal on the server, so this deployment installs `psql`. For the demonstration, use a local administrative connection to inspect the structure without changing it. Do not execute destructive commands against real data during the demonstration:

```bash
sudo -u postgres psql secondstory
# Inside psql: \du, \dn+, \dt, \dp, \d accounts_user
```

Evidence of production database permissions should show the runtime identity, its non-owner status, its table and column grants, and actual DDL rejection. An account name alone does not establish that its permissions are safe.

## 5. SSH and Secret Files

Keep the AWS private key on your own computer, not in the server's home directory or source archive. Do not enter passwords through `export PASSWORD=...`, connection URLs or shell arguments. Use interactive input or the randomly generated files provided by this deployment. Clearing shell history does not undo a password exposure; rotate an exposed password.

Inspect SSH's effective configuration with `sudo sshd -T`. The intended hardened settings are `pubkeyauthentication yes`, `passwordauthentication no`, `kbdinteractiveauthentication no` and `permitrootlogin no`. If changes are required, use a configuration file under `/etc/ssh/sshd_config.d/` and run `sudo sshd -t`. **Keep the existing connection open and confirm that key authentication works in a second window before reloading SSH.** Ubuntu and cloud images may contain multiple overriding configuration files, so use the effective output of `sshd -T` as the authority. The deployment scripts do not blindly change SSH settings and risk locking you out.

Nginx's public document root contains only `frontend/dist`, with separate mappings for static files and media. Access to dotfiles, source paths, `.py` files, `.env` files and keys is denied. Uploaded media is served as static content and is not executed. Verify these protections with actual requests, as configuration text alone is insufficient evidence.

## 6. Updates and Backups

Test locally, rebuild the frontend and securely upload a new source directory:

```bash
sudo bash /tmp/secondstory-new-source/deploy/update.sh /tmp/secondstory-new-source
sudo bash /srv/secondstory/current/deploy/backup.sh
```

An update saves a database dump, then stops both application services, applies migrations, reapplies permissions, collects static files and switches releases. If migration fails, the services remain stopped while the error is investigated. The script does not automatically reverse migrations or clear the database. Copy database backups, media and environment secrets to protected storage on another host, and test restoration. Backups contain passwords or user data and must not be uploaded to Git.

Updates use a shared Python environment. A code rollback must therefore restore the matching dependency versions and first establish whether the old code is compatible with the current database schema. Database rollback requires a maintenance window and an explicit recovery plan; changing the code symlink alone is not a complete rollback. Regularly check free space on small EBS volumes and the space used by older backups.

## 7. Practical Verification and Report Evidence

Check the services, reboot EC2, reconnect and confirm that the application starts without manual intervention:

```bash
systemctl is-enabled nginx postgresql secondstory@1 secondstory@2
systemctl is-active nginx postgresql secondstory@1 secondstory@2
sudo nginx -t
sudo journalctl -u secondstory@1 -u secondstory@2 --since '10 minutes ago' --no-pager
# After completing a backup, perform an actual reboot and open the HTTPS URL from another computer.
```

Nginx logs the upstream socket and timing for each API request. These records can show that both upstream services receive requests. Having two uWSGI services does not itself demonstrate support for five simultaneous users; test concurrency directly.

Prepare five separate ordinary test accounts. Do not enable MFA on these accounts if the unattended test cannot complete it. Store their passwords in a JSON file outside the repository that only you can read. Run the repository's `verify.py`; use `--help` for the exact argument format:

```bash
chmod 600 /private/accounts.json
python3 deploy/verify.py https://PUBLIC_HOST \
  --accounts /private/accounts.json --output /private/a3-verification.json
```

The automated checks cover HTTPS and HTTP redirection, static resources, selected sensitive paths, five account logins, cookies and CSRF, rejection of ordinary users by management APIs, and concurrent reads. They do not replace the following manual checks or claim that every A3 requirement has passed:

| Check | Expected result or evidence |
| --- | --- |
| Five group members using the application simultaneously | Each member logs in, searches, browses and comments, and the group completes actions such as placing orders and recording simulated payments; record timing, failures and latency |
| Order workflow | The buyer orders and pays, the seller marks the item shipped, and the buyer confirms receipt and reviews it; cancellation and simulated refunds also work |
| Upload persistence | Uploaded avatars and listing images remain available after reboot and update |
| Moderation | Ordinary accounts cannot call moderation APIs; moderators can hide and restore listings and comments, with reasons and an audit log |
| Protection against unauthorised access | Users, including other sellers, cannot modify listings, operate on orders or change addresses that do not belong to them |
| Sessions | Tampering with an invalid session cookie does not grant a logged-in or administrator identity; logout invalidates the session |
| CSRF | Write requests with a missing or incorrect CSRF token are rejected |
| XSS and SQL injection | Harmless test strings appear only as text and cannot execute scripts or change query logic; inspect ORM parameterisation and the places where output is rendered |
| Production errors | DEBUG=False; invalid input receives an appropriate error, and public responses contain no tracebacks, source code or configuration |
| File isolation | `.env`, `.git/config`, Python source, private keys and system files cannot be retrieved over HTTP |
| Database | The runtime role cannot perform DDL, cannot UPDATE or DELETE audit records, and cannot update user privilege flags |
| SSH and firewall | SSH uses key authentication only; port 22 is restricted by source IP; database and development ports are not public; the AWS private key is not on the server |
| Certificates and reboot | HTTPS uses a trusted certificate, the renewal rehearsal succeeds, and services and data remain available after reboot |

Save screenshots, command output, Nginx configuration and verification results with secrets removed. Use the Canvas A3 report template and address both deployment tiers and all twelve security requirements. State the instance, disk and operating system, the final code commit, service topology, limitations and measured results. Mark any test that has not been performed as "not yet verified"; this guide is not evidence of completion. Before the demonstration, confirm that Learner Lab is running, the website is reachable and every group member will attend.
