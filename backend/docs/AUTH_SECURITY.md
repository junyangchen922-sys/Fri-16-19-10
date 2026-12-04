# User Authentication and Management: Review, Implementation and Demonstration

Review date: 2026-10-20. This review used the user-provided User Authentication and Management (4%) rubric image. Implementation observations and recorded verification results below refer to that date.

## Review findings

Before these changes, the implementation **did not meet the requirements**: basic registration, login and logout existed, but registration checked only password length; there was no failed-login lockout or complete advanced measure. New-device alerts consisted only of a profile field and a switch, without notification logic.

The implementation reviewed on 2026-10-20 covered the rubric's requirement for **at least two simple measures and one advanced measure**:

| Rubric requirement | Implementation | Frontend entry point or feedback |
| --- | --- | --- |
| Username/password registration, login and logout | Django password hashing, database sessions and session deletion on logout | Registration page, login page and avatar menu's Sign out action |
| Simple measure: password complexity | Shared registration and password-change validation: at least 8 characters, letters and numbers, mixed case or punctuation, no common passwords and no excessive similarity to the username or email | Rules and backend field errors appear on registration and password-change forms |
| Simple measure: failure limits and lockout | 5 failed attempts for an account within a 15-minute window trigger a 15-minute lockout; the IP window allows 30 failures; database counters and row locks enforce limits; username/email aliases, case differences and surrounding spaces share the same account counter | Login-page explanation; 429 responses include waiting time in seconds and Retry-After |
| Advanced measure: MFA | Authenticator TOTP; a correct password creates only a 5-minute temporary challenge; login completes only after validating an authenticator or recovery code | Account & security → Set up MFA; second step on the login page |
| MFA security and recovery | Shared secrets are encrypted with Fernet; each authenticator time step can be used only once, with adjacent steps accepted; 8 recovery codes of 128 bits each are returned once, stored only as password hashes and deleted after use | Setup steps, recovery-code download and remaining-code count; disabling requires a password and second factor |
| Logout invalidates the session | Django logout deletes the server session; enabling or disabling MFA increments the authentication version and revokes other sessions; changing the password invalidates old challenges | UI caches are cleared only after successful logout; network failures produce explicit feedback |
| Backend enforcement with clear frontend feedback | All checks run on the backend; public registration/login/MFA write endpoints also enforce CSRF | Form rules, authenticator setup instructions, and feedback for expired, invalid or previously used codes and account lockouts |

Alternative measures not selected—CAPTCHA, email activation, OAuth/JWT, device/location notifications and idle timeouts—are excluded from this compliance finding. The existing `new_device_alerts` field remains for API compatibility, but the non-functional frontend switch was removed. Device notifications are not claimed as implemented.

## Usage and demonstration

1. During registration, try lowercase-only, numeric-only or common passwords and confirm that the backend rejects them. Register and sign in with a password that satisfies the rules.
2. Open Account & security → Set up MFA and enter the current password. In Google Authenticator, Microsoft Authenticator, Aegis or another TOTP app, choose manual key entry, select Time-based and copy the key shown on the page.
3. Enter the app's 6-digit code to confirm activation, then download and securely retain the 8 recovery codes. The setup challenge expires after 5 minutes; MFA remains disabled until confirmation.
4. Sign out and sign in again. A correct password alone still does not permit access to protected APIs; the page requests a second factor. Enter a **new** authenticator code or a recovery code to enter the marketplace. The code used to enable MFA has already been consumed, so wait for the next code.
5. After using a recovery code, sign out and sign in again. Reusing that code should be rejected. Account & security displays the number of codes remaining.
6. Enter an incorrect password or second factor 5 times and confirm a 429 response. A correct password must not bypass the lockout. Access resumes after 15 minutes. Switching between username and email must not bypass the shared counter.
7. Disable MFA requires the current password and an unused authenticator or recovery code. Enabling or disabling MFA revokes sessions in other browsers.
8. Replay the old sessionid after logout; the response should be 401. Django admin password login uses the same failure counters. Administrators with MFA enabled must complete the application's second-factor step before visiting `/admin/`; the native admin login cannot bypass MFA.

## API

The path prefix is `/api/v1`, with optional trailing slashes. Write requests carry the cookie and `X-CSRFToken`. First call `GET /auth/csrf` to obtain the token; for cross-host requests, read `csrfToken` from the response body.

| Method | Path | Request and result |
| --- | --- | --- |
| POST | /auth/login | `{username,password}`; returns `{user}` without MFA; with MFA, returns `{mfa_required:true,expires_in:300}` without returning a user or establishing a fully authenticated session |
| POST | /auth/login/mfa | `{code}`; the temporary challenge is bound to the current browser's server session; success returns `{user}` |
| GET | /auth/mfa | Requires login; returns `{enabled,recovery_codes_remaining}`, without the secret or recovery codes |
| POST | /auth/mfa | Requires login and `{password}`; returns the secret, otpauth URI and expiry in seconds, without enabling MFA yet |
| POST | /auth/mfa/confirm | Requires login and `{code}` for a recent setup in the same browser; success enables MFA and returns recovery codes once |
| POST | /auth/mfa/disable | Requires login and `{password,code}`; deletes the MFA device after validating both factors |

Temporary MFA challenges contain no plaintext password. Sensitive responses use `Cache-Control: no-store`. Database row locks prevent concurrent processes from bypassing lockout counters or reusing recovery codes.

## Running and deployment

```sh
cd backend
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate
```

At the 2026-10-20 review, the local database had applied `accounts.0004_authattempt_user_auth_version_mfadevice`. The implementation added the `pyotp` and `cryptography` dependencies.

- Use HTTPS and a random, stable `DJANGO_SECRET_KEY` in production. `DJANGO_DEBUG=false` enables Secure cookies. Host the frontend and backend on the same site; during development, consistently use either localhost or 127.0.0.1 to avoid losing SameSite cookies.
- Optionally configure a separate `MFA_ENCRYPTION_KEY` in Fernet format; otherwise, it is derived from Django's SECRET_KEY. Retain the key alongside database backups. Replacing it directly makes existing shared secrets undecryptable, so rotation requires migrating the encrypted data.
- Source-based rate limiting reads `REMOTE_ADDR` and does not trust user-supplied `X-Forwarded-For`. A reverse-proxy deployment must establish the real client address at the trusted boundary.
- `auth_version` is included in the session authentication hash. This upgrade requires pre-upgrade sessions to sign in again. Enabling or disabling MFA retains the current verified session and immediately invalidates other sessions.
- Users without an authenticator who lose all recovery codes cannot bypass the second factor. This version provides no manual identity-verification or email recovery workflow. Before exhausting recovery codes, a user with a valid authenticator can disable and re-enable MFA to generate a new set.

## Verification

Historical results recorded on 2026-10-20: **471 PostgreSQL backend tests passed** and **202 frontend tests passed**. The TypeScript/Vite production build, Django system and migration checks, and diff-format checks also passed. Browser verification completed MFA setup, logout, the login challenge and recovery-code login. These are recorded results from that date, not a new test run.

- Backend coverage included password validation, CSRF, shared lockout counting for password and MFA failures, challenge expiry and invalidation after password changes, authenticator-code replay protection, hashed and single-use recovery codes, revocation of other sessions when MFA changes, replay of old cookies after logout, and protection against admin-login bypass.
- PostgreSQL concurrency tests: among 6 simultaneous failed-login requests, only the first 4 returned ordinary authentication errors before lockout took effect. Concurrent use of the same recovery code allowed only 1 success.
- Frontend coverage included the second login step, lockout and expiry feedback, setup confirmation and recovery codes, disabling requirements, the CSRF response token, and retaining the session when logout fails.

## Technical references

- [Django's official password-validation documentation](https://docs.djangoproject.com/en/5.1/topics/auth/passwords/): custom registration explicitly calls `validate_password`.
- [Official PyOTP documentation](https://pyauth.github.io/pyotp/): secret protection, one-time-code replay prevention and failure limits.
