# Security

No regulatory compliance claim is made. This is an engineering record of controls and of checks that were actually run.

## Checks run (this build, development machine)
| Check | Tool | Result |
|---|---|---|
| Static security analysis | `bandit -r src` | 0 issues (1 documented `nosec B105`: comparison against the dev-default secret sentinel) |
| Dependency vulnerabilities | `pip-audit` | "No known vulnerabilities found" (the local project itself is not on PyPI and is skipped) |
| Lint | `ruff check src tests migrations` (rules E,F,I,B,S,UP; E501 off) | clean |
| Types | `mypy src` | clean (31 files) |
| Authorisation matrix | `tests/test_authz_matrix.py` | 300 role x endpoint cases pass |
| CSRF / XSS / SQLi / headers | `tests/test_security.py` | 56 cases pass |
| Upload abuse | same file | non-images, PHP/SVG/HTML payloads, GIF, truncated JPEG, PNG/JPEG magic with garbage, type/content mismatch, oversize, huge dimensions, polyglot (JPEG+PHP) all rejected or neutralised; EXIF and GPS removed; random file names; path traversal blocked; unapproved photos not public |
| Browser | Playwright e2e (13) | no console errors/CSP violations on the key pages |
Not done: external penetration test, fuzzing, load/DoS testing, TLS/proxy configuration review on a real host, secret scanning in CI, backup/restore drill.

## Permission table (capability -> roles)
| Capability | Roles |
|---|---|
| Read public data, API reads, submit a correction | anyone |
| Saved searches, collections, alerts, account | user, analyst, contributor, moderator, admin |
| Advanced search, compare, reports, exports, API keys | analyst, moderator, admin |
| Submit field observation | contributor, moderator, admin |
| Corrections queue, observation moderation, report approval, official inspections | moderator, admin |
| Ingestion, recompute, users and roles, audit log | admin |
| See risk indicator results (pages, API, collections) | analyst, moderator, admin (or everyone if `TL_PUBLIC_INDICATORS=true`) |
Full-dataset (commercial) export: nobody while `TL_COMMERCIAL_EXPORTS=false`.

## Controls
- Passwords: argon2id; minimum 10 characters; common-password check; generic failure message; constant-time verify against a dummy hash for unknown users; lockout 15 min after 5 failures; sign-in rate limit per IP.
- MFA: TOTP required for analyst, moderator and admin (forced enrolment on first sign-in; workspace unreachable until done); seed encrypted at rest (Fernet, key derived from `TL_SECRET_KEY`).
- Sessions: signed cookie, 8 h, reset at login (fixation), cleared at logout; deactivated users lose access on the next request; `Cache-Control: no-store` on workspace/auth pages.
- CSRF on all non-GET requests; `next=` only same-site paths.
- Output escaping by Jinja autoescape; CSP `default-src 'self'` with no inline script or style; `X-Frame-Options: DENY`, `nosniff`, referrer and permissions policies.
- SQL: SQLAlchemy parameters; FTS input reduced to quoted prefix tokens.
- CSV exports neutralise spreadsheet formulas.
- Uploads: 5 MB cap, magic-byte check, Pillow decode, dimension cap, re-encode to JPEG (drops metadata and appended data), random names outside the static tree, served only through a route that enforces moderation status; faces/plates guidance and consent checkbox.
- Audit log (append-only in the application): sign-in outcomes, MFA, role changes, exports, ingestion, moderation, corrections, report decisions, key creation/revocation.
- API keys: shown once, SHA-256 stored, prefix lookup, revocable, bound to an owner with an analyst role; export rate limit 20/hour/user.
- Config: `TL_SECRET_KEY` required when `TL_ENV` is staging or production (startup fails otherwise); `.env.example` only.

## Residual risks and recommendations
1. Rate limiting is in-memory per process. Behind several workers it is weaker; use the reverse proxy or Redis.
2. No TLS termination in the app; deploy behind HTTPS and set `TL_SECURE_COOKIES=true`.
3. Database and uploads are not encrypted at rest by the app; use disk/volume encryption. Only TOTP seeds are field-encrypted.
4. No email verification or password reset flow (no mail integration); recovery is admin-assisted. Add before public sign-up.
5. Sign-up is open and creates a low-privilege `user`; abuse controls are limited to IP rate limits.
6. Admin-created accounts get roles by an admin; there is no separate identity-proofing for field contributors.
7. Defamation risk from naming suppliers next to indicators is a legal, not technical, risk; see KNOWN-LIMITATIONS.
8. Personal data: officials/directors are not modelled; supplier names are as published. Kenya's Data Protection Act 2019 needs a legal opinion (controller registration, lawful basis, data-subject requests). No compliance is claimed.

## Reporting
Security issues: contact the product owner (no public contact is configured yet).
