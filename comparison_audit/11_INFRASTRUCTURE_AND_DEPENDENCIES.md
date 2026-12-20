# 11 — Infrastructure, Configuration & Dependencies Comparison

> **Secret Hygiene:** No actual `.env` files, keys, or passwords are exposed. Only `.env.example`, `.env.render.example`, settings modules, Docker files, and scripts are analyzed.

---

## 1. Python & Package Dependency Comparison

| Package | Project A (`backend/requirements.txt`) | Project B (`ENPRacingTeam101/backend/requirements.txt`) | Notes / Conflict Risk |
|---|---|---|---|
| **Python runtime** | `3.12–3.14` (`Dockerfile`: `python:3.14-slim`; `ruff.toml`: `py312`) | `3.12+` (no Dockerfile) | Compatible; align `ruff.toml` target with Dockerfile |
| `Django` | `6.1.2` | `6.1.1` | Patch upgrade in A (safe) |
| `djangorestframework` | `3.18.3` | `3.18.1` | Patch upgrade in A (safe) |
| `djangorestframework_simplejwt` | `5.5.1` | `5.5.1` | Identical |
| `django-cors-headers` | `4.9.0` | `4.9.0` | Identical |
| `django-environ` | `0.14.0` | `0.14.0` | Identical |
| `PyJWT` | `2.15.0` | `2.14.0` | Minor bump in A (safe) |
| `psycopg` & `psycopg-binary` | `3.3.6` | `3.3.6` | Identical |
| `redis` | `8.1.0` | `8.1.0` | Identical |
| `openpyxl` | `3.1.5` | `3.1.5` | Identical |
| `pillow` | `13.0.0` | `13.0.0` | Identical |
| `pypdf` | `6.21.4` | **`7.2.0`** | **MAJOR VERSION CONFLICT (`6.x` vs `7.x`):** A uses `pypdf.apply_configuration(...)` (`assistant/reading.py:69-75`); B uses coordinate visitor extraction (`bom/services/pdf_import_service.py`). Must test both `assistant` OCR/PDF and `bom` PDF importer on one unified `pypdf` version! |
| `reportlab` | `5.0.1` | **`5.1.3`** | Minor version bump in B (verify both `reporting/exports.py` and `bom/exporters/*` on `5.1.3`) |
| `pgvector` | **`0.5.1`** | *(missing)* | Required by Project A's `apps.assistant` (`VectorField`, `CosineDistance`) |
| `drf-spectacular` + `drf-spectacular-sidecar` | **`0.30.0`** / **`2026.10.1`** | *(missing)* | Required by Project A's `/api/schema/`, `/api/docs/`, and Frontend A `npm run api:types` |
| `attrs`, `jsonschema`, `PyYAML`, `inflection`, `uritemplate`, `referencing`, `rpds-py` | Pinned in A | *(missing)* | Transitive dependencies of `drf-spectacular` |
| `ruff` | `requirements-dev.txt` (`0.17.1`) | *(missing)* | Dev linter in A |
| `gunicorn` | `requirements-prod.txt` (`26.2.0`) | *(missing)* | Production WSGI server in A |

---

## 2. Database, Cache, Async, Storage & Middleware Configuration

| Subsystem | Project A (`backend/config/settings.py`) | Project B (`ENPRacingTeam101/backend/config/settings.py`) | Consolidation Implication |
|---|---|---|---|
| **PostgreSQL Config** | Supports **both** `DATABASE_URL` (Neon/Render cloud) AND `DB_*` vars; `DB_SSLMODE`, `CONN_MAX_AGE`, `CONN_HEALTH_CHECKS`, automatic PgBouncer `-pooler` detection (`DISABLE_SERVER_SIDE_CURSORS=True`, `settings.py:339-368`). | `DB_*` vars only (`settings.py:191-200`). No `DATABASE_URL`, no pooling/SSL options. | Retain A's `database_settings(env)`. |
| **PostgreSQL Extensions & Schemas** | `pgvector` (`assistant.0001`), `btree_gist` (`equipment.0001`), `"ranking"` schema (`task_management.0001`). | `btree_gist` (`equipment.0001` & `task_management.0001`), `"ranking"` schema (`task_management.0001`), `GeneratedField` (`task_management.DependencyReliefInterval`). | Unified DB uses `pgvector/pgvector:pg16` with `vector`, `btree_gist`, and `"ranking"` schema. |
| **Redis / Cache** | `RedisCache` (`REDIS_URL`), PLUS dev-only `REDIS_URL=locmem://` fallback refused when `DEBUG=False` (`settings.py:239-252`). | `RedisCache` (`REDIS_URL`) only. | Retain A's cache config. |
| **Celery / Channels / WebSockets** | **None installed.** Stock `wsgi.py` & `asgi.py`. | **None installed.** Stock `wsgi.py` & `asgi.py`. | Zero conflict; both are standard synchronous WSGI apps. |
| **Background Tasks & Schedulers** | Django 6 **`django.tasks`** (`ImmediateBackend`, swappable via `TASKS_BACKEND`), daemon `threading.Thread` for `assistant` indexing, `run_scheduler` container in `docker-compose.prod.yml`. *(Bug in `run_scheduler.py`: Sunday 07:00 tie-break starves `send_weekly_report`!)* | Synchronous `transaction.on_commit()` callbacks; expects external cron for `send_deliverable_alerts`. | Retain A's `django.tasks` + `run_scheduler`, fix Sunday tie-break bug, and wire `send_deliverable_alerts` into scheduler! |
| **Email Infrastructure** | `BrevoBackend` (HTTPS API for hosts blocking SMTP like Render), custom `SMTPBackend` (suppresses `@example.invalid`/RFC 2606 domains to console), `EMAIL_TIMEOUT=20`, `EMAIL_FILE_PATH` (E2E), `FRONTEND_URL`, `setup_email` wizard. Plain-text localized emails. | Standard `console`/`smtp` backend, no timeout, no Brevo, no demo-domain filter, `SITE_URL` (equivalent to A's `FRONTEND_URL`), `NOTIFICATION_TIMEZONE`, `REMINDER_DAYS_BEFORE`, `DELIVERABLE_LATE_MAX_WARNINGS`, HTML+TXT `templates/emails/`. | Unify `FRONTEND_URL`/`SITE_URL`, keep A's `BrevoBackend`/`SMTPBackend`, adopt B's HTML email templates (localized) & reminder env settings! |
| **Static & Media Files** | `STATIC_ROOT = BASE_DIR / "staticfiles"` (served by Caddy); `MEDIA_ROOT` **never mounted publicly** (all downloads API-gated). `DOCUMENT_MAX_UPLOAD_MB = 50`. | No `STATIC_ROOT`; `MEDIA_URL = "/media/"`, `SERVE_MEDIA = True` default serves `MEDIA_ROOT` **unauthenticated** via `django.views.static.serve` (`config/urls.py:38-46`). Adds `BUDGET_ITEM_PHOTO_MAX_BYTES = 5MB` & `BUDGET_DEFAULT_ROV_CONTINGENCY_RATE = 0.15`. | **Keep A's private media model:** serve `BudgetItem` photos through an authenticated API endpoint (like `documents`) instead of exposing `/media/` publicly! |
| **CORS, CSRF & Security** | `CORS_ALLOW_HEADERS = (*default_headers, "x-csrf-token")`, `NUM_PROXIES`, env-configurable `api_throttle_rates`, full `if not DEBUG:` HTTPS/HSTS/cookie hardening, `members.E001` `SECRET_KEY` check, `QuietTestRunner`. | Missing `CORS_ALLOW_HEADERS`, missing `NUM_PROXIES`, missing `if not DEBUG:` hardening, weak `SECRET_KEY=changeme` in `.env.example`, no `SECRET_KEY` check. | Strictly retain A's entire security & middleware stack. |
| **Localization & Timezone** | `LANGUAGE_CODE = "fr"`, `LANGUAGES = [fr, en, ar]`, `TIME_ZONE = "Africa/Algiers"`, `LocaleMiddleware`, `MemberLanguageMiddleware`, `LOCALE_PATHS = [locale, locale_overrides]`, `scripts/translations.ps1`. | `LANGUAGE_CODE = "en-us"`, `TIME_ZONE = "UTC"`, no `LocaleMiddleware`, no `locale/` files. | Strictly retain A's `Africa/Algiers` & trilingual i18n; wrap B's user-facing strings in `gettext_lazy`. |

---

## 3. Docker, Environment & Production Deployment Comparison

| Artifact | Project A | Project B | Risk / Finding |
|---|---|---|---|
| **Dev `docker-compose.yml`** | Binds PG (`5432`) & Redis (`6379`) to `127.0.0.1` & `[::1]` only; dynamic `$$POSTGRES_USER`/`$$POSTGRES_DB` healthcheck; Redis healthcheck; reads unified root `.env` (`DB_*` w/ `POSTGRES_*` fallback). *(Note: dual `127.0.0.1` + `[::1]` triggers occasional Windows Docker Desktop `wslrelay` port race.)* | Binds PG (`5432`) & Redis (`6379`) to **`0.0.0.0`** (exposed on LAN!); hardcodes `pg_isready -U enp -d enp_erp`; no Redis healthcheck; same container names (`enp_racing_team_db`, `enp_redis` — collides if both stacks run). | Retain A's `docker-compose.yml` (consider documenting IPv4-only Windows workaround). |
| **Env Files** | Unified root `.env.example` (42 lines, empty `SECRET_KEY=`) + `frontend/.env.render.example` (Render + Neon cloud). `members.W001` deprecates `backend/.env`. | Split root `.env.example` (3 lines `POSTGRES_*`) + `backend/.env.example` (weak `SECRET_KEY=changeme`). | Retain A's unified root `.env` convention; append B's `REMINDER_DAYS_BEFORE`, `DELIVERABLE_LATE_MAX_WARNINGS`, `BUDGET_DEFAULT_ROV_CONTINGENCY_RATE`, `BUDGET_ITEM_PHOTO_MAX_BYTES`. |
| **Production Stack** | Complete: `docker-compose.prod.yml` (6 services: `db`, `redis`, `api`, `web`, `scheduler`, `backup`), `backend/Dockerfile` (`python:3.14-slim` + gunicorn), `frontend/Dockerfile` (multi-stage `node:24-slim`), `deploy/Caddyfile` (TLS + blocks `/admin`, `/api/docs`, `/api/schema` outside `private_ranges`), `deploy/backup_loop.sh` (nightly 03:00 `pg_dump` + media tar, 14-day retention), `scripts/{deploy_prod,backup_prod,manage_prod,start_erp,stop_erp,set_email,check_all,translations}.ps1`, `website/` (independent Next.js + Three.js public showcase). | None. | **Deployment Bug Found in A:** `scripts/deploy_prod.ps1:40` references `backend/.env.prod.example`, which is **missing from the repository** — first-time production bootstrap fails unless created manually. |
