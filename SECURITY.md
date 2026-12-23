# Security Policy

## Project Status

MarketEye is a personal portfolio / R&D prototype and is **not a certified production security product**. It has not undergone formal third-party penetration testing, SOC 2 / ISO 27001 audit, or legal/regulatory certification. Do not rely on this repository as a drop-in production compliance system without independent engineering, security, and legal review.

## Reporting a Vulnerability

- **Security contact:** Report vulnerabilities privately via GitHub Security Advisories at https://github.com/AMM-hub/MarketEye-Food-Delivery-Intelligence/security/advisories/new
- Please do **not** open public GitHub issues containing exploit details, credentials, or sensitive evidence samples.

## Demo Credentials & Environment Hardening

- Seeded demo logins exist **only** when `APP_ENV=development` (`backend/app/seed/bootstrap.py`). Seeding default demo accounts and passwords is explicitly refused outside `APP_ENV=development`.
- Outside `APP_ENV=development`, `Settings.validate_production_secrets` (`backend/app/core/config.py`) refuses to start the application with empty, default, known-weak, or fewer-than-32-character `JWT_SECRET` values.

## Known Scope & Security Limitations

- **No MFA implemented:** User records default `mfa_enabled=False` and multi-factor authentication challenges are not implemented.
- **Per-process login rate limiting:** `LoginRateLimiter` (`backend/app/core/security.py`) tracks failed login attempts in process memory and is not shared across multiple worker processes or replicas. Reverse-proxy `X-Forwarded-For` headers are ignored unless the peer IP is configured in `TRUSTED_PROXY_IPS`.
- **Zero production-authorised data sources:** All live delivery-platform collectors remain disabled pending `TODO(counsel)` legal/licensing sign-off. No scraping, CAPTCHA solving, or live platform polling is active.
- **Dependency and secret hygiene:** CI checks secret history (`gitleaks`) and dependency advisories (`pip-audit`, `npm audit`), separating full report-only visibility from high/critical blockers without suppressing advisories.

## Accepted Dependency Advisories (Unfixable Only)

`pip-audit` is a release-blocking gate, but a blocking gate is useless if no fix exists.
`backend/scripts/pip_audit_gate.py` therefore fails on **every** advisory that has a
published fix version, and lets an unfixable advisory pass only when it is listed in
`backend/security/accepted-advisories.json` with a written rationale, compensating
controls, and an expiry date (max 180 days, after which CI fails again until re-reviewed).
The full, unsuppressed audit output is still printed in the report-only step on every run.

| Advisory | Package | Why accepted | Compensating control | Expires |
| --- | --- | --- | --- | --- |
| GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940 | pillow 13.0.0 | No fixed release exists (OSV range `introduced=0`, `last_affected=13.0.0`; 13.0.0 is the newest release on PyPI), so no pin or downgrade can clear it. | The flaw requires `PIL.ImageMath` integer divide/modulo against a `-1` operand on a mode-`I` image. The backend never imports `ImageMath` (asserted by `tests/test_dependency_advisory_acceptance.py`); Pillow is used only for decode, `convert("RGB")`, a resize-and-pixel-compare dHash, `ImageDraw.rectangle` masking and PNG re-encode in `app/engines/redaction.py`. Worst case per the advisory is a crash (SIGFPE), not memory corruption. | 2027-06-20 |
