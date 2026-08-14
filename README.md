# PropertyPulse

A multi-tenant property management and tenant-compliance platform for landlords and property managers: units, tenants, leases, compliance documents, and maintenance requests, with automated lease-expiry and compliance-deadline notifications.

Small-to-mid property management companies typically track this across spreadsheets and email. Leases silently expire and compliance documents (fire safety certificates, insurance, inspection reports) lapse without anyone noticing until an inspection or legal issue forces the question. PropertyPulse centralises this with automated deadline tracking, a proper audit trail, and row-level data isolation between companies sharing the same platform.

## Architecture

```mermaid
flowchart LR
    subgraph Client
        RF["React + Vite SPA<br/>(staff dashboard + tenant portal)"]
        Browser["Browser: Django Admin<br/>(superuser back-office)"]
    end

    subgraph Backend["Django Backend"]
        API["DRF API<br/>JWT auth, company-scoped"]
        AdminSite["Django Admin<br/>Session + CSRF auth, superuser-only"]
    end

    subgraph Workers["Background Processing"]
        Beat["Celery Beat<br/>daily schedule (default 8am)"]
        Worker["Celery Worker<br/>deadline_scanner task"]
    end

    subgraph Data["Data Layer"]
        PG[("PostgreSQL<br/>relational core")]
        Mongo[("MongoDB<br/>compliance-document metadata")]
        Redis[("Redis<br/>Celery broker/backend + dashboard cache")]
    end

    RF -- "Authorization: Bearer <JWT>" --> API
    Browser -- "session cookie + CSRF token" --> AdminSite

    API --> PG
    API -- "compliance metadata" --> Mongo
    API -- "dashboard summary read" --> Redis
    AdminSite --> PG

    Beat -- "triggers on schedule" --> Worker
    Worker -- "broker + result backend" --> Redis
    Worker -- "scans leases/documents" --> PG
    Worker -- "writes dashboard:deadlines:{company_id}" --> Redis
```

Everything runs locally via Docker Compose, at zero cost — no paid services anywhere in the stack.

## Screenshots

### Frontend

<table>
<tr>
<td width="50%"><img src="screenshots/login-page.png" alt="Login page"><br><sub>Login</sub></td>
<td width="50%"><img src="screenshots/home-page.png" alt="Staff dashboard"><br><sub>Dashboard</sub></td>
</tr>
<tr>
<td width="50%"><img src="screenshots/property.png" alt="Properties page"><br><sub>Properties</sub></td>
<td width="50%"><img src="screenshots/tenants.png" alt="Tenants page"><br><sub>Tenants</sub></td>
</tr>
<tr>
<td width="50%"><img src="screenshots/leases.png" alt="Leases page"><br><sub>Leases</sub></td>
<td width="50%"><img src="screenshots/compilance.png" alt="Compliance documents page"><br><sub>Compliance</sub></td>
</tr>
<tr>
<td width="50%"><img src="screenshots/maintanence-requests.png" alt="Maintenance requests page"><br><sub>Maintenance requests</sub></td>
<td width="50%"></td>
</tr>
</table>

### Django admin

<table>
<tr>
<td width="50%"><img src="screenshots/control-panel-login.png" alt="Django admin login"><br><sub>Admin login</sub></td>
<td width="50%"><img src="screenshots/control-panel-home.png" alt="Django admin index"><br><sub>Admin home</sub></td>
</tr>
<tr>
<td width="50%"><img src="screenshots/companies.png" alt="Companies list in admin"><br><sub>Companies</sub></td>
<td width="50%"><img src="screenshots/users.png" alt="Users list in admin"><br><sub>Users</sub></td>
</tr>
<tr>
<td width="50%"><img src="screenshots/property-units.png" alt="Properties and units in admin"><br><sub>Properties &amp; units</sub></td>
<td width="50%"><img src="screenshots/tenants-admin.png" alt="Tenants list in admin"><br><sub>Tenants</sub></td>
</tr>
<tr>
<td width="50%"><img src="screenshots/leases-admin.png" alt="Leases list in admin"><br><sub>Leases</sub></td>
<td width="50%"><img src="screenshots/compilance-doc.png" alt="Compliance documents in admin"><br><sub>Compliance documents</sub></td>
</tr>
<tr>
<td width="50%"><img src="screenshots/maintanence-admin.png" alt="Maintenance requests in admin"><br><sub>Maintenance requests</sub></td>
<td width="50%"></td>
</tr>
</table>

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Backend | Django + Django REST Framework | Complex relational data model + a free, customisable admin back-office, on top of a clean REST API for the SPA — see [Why Django](#why-django) |
| Frontend | React + Vite | SPA for tenant-facing and staff-facing views, kept entirely separate from the Django admin |
| Primary DB | PostgreSQL 16 | Properties, units, tenants, leases, users, notifications, maintenance requests |
| Secondary DB | MongoDB 7 | Variable-schema compliance-document metadata — see [MongoDB vs. JSONB](#mongodb-vs-postgresql-jsonb) |
| Background jobs | Celery + Celery Beat | Async deadline scanning and notification dispatch, outside the request/response cycle |
| Broker / cache | Redis 7 | Celery broker + result backend, and the dashboard's deadline-summary cache |
| Auth | djangorestframework-simplejwt + Django sessions | Two auth schemes, two surfaces — see [Dual authentication](#dual-authentication) |
| Audit trail | django-simple-history | Field-level history on Lease and Tenant records |
| File storage | Local disk, Docker volume | Lease PDFs and compliance certificates |
| Testing | pytest, pytest-django, DRF's APITestCase | Full suite in `backend/tests/`, run in CI on every push |
| CI/CD | GitHub Actions | `.github/workflows/ci.yml` |

Every component above is free: official Docker images, open-source packages, and GitHub Actions' free tier (unlimited minutes on public repos, 2,000/month on private ones).

## Why Django

This project's core requirement is a genuinely complex relational data model — properties, units, tenants, leases, documents, and maintenance requests, with many-to-many and historical relationships — plus an internal-tool admin interface for staff to manage records directly. Django's ORM and built-in admin panel are purpose-built for exactly this: a working, customisable back-office UI comes for free instead of hand-built CRUD screens, and DRF's serializers/viewsets give a clean REST API on top of the same models with minimal duplication. That's a different justification from an async/AI-speed framework choice or a typed-enterprise-correctness choice — this is the project where batteries-included rapid development for a data-heavy internal tool is the deciding factor.

## Multi-tenancy and row-level isolation

PropertyPulse serves multiple property management companies from one deployment. Every model holding company-specific data inherits `CompanyScoped` (`backend/core/mixins.py`), which adds a `company` foreign key and swaps in `TenantAwareManager` (`backend/core/managers.py`) as its manager. That manager overrides `get_queryset()` to filter by whichever company is currently in scope — read via a thread-local variable, never trusted from request input.

Two things set that thread-local, for the two different auth surfaces:

- `core/middleware.py`'s `CurrentCompanyMiddleware` — for the Django admin (session-authenticated requests).
- `core/mixins.py`'s `CompanyScopedViewMixin` — for the DRF/JWT API, since JWT users aren't resolved until DRF's own authentication runs, after Django's WSGI-level middleware has already finished.

Superusers get an explicit **bypass** (`set_bypass_company_scoping()`), so the admin can manage every company at once — a documented design choice, not an oversight: **the Django admin is for superusers managing the platform across companies; property-management staff use the React frontend, authenticated via JWT and scoped to their own company.**

If no company is in scope and bypass isn't active, the manager fails closed to an empty queryset rather than an unfiltered one — a bug in the scoping wiring shows up as "nothing found," never as another company's data leaking through.

This is verified by an automated test (`backend/tests/test_multi_tenancy.py`) that creates two companies, authenticates as Company B, and requests a resource belonging to Company A — asserting the response is **404, not 403 or 200**. 404 is deliberate: it doesn't confirm the resource exists, which is the correct behaviour for row-level isolation. This test runs in CI on every push and fails the build if it regresses.

## MongoDB vs. PostgreSQL JSONB

Compliance-document metadata genuinely varies by document type:

- A **fire safety certificate** needs `inspection_date`, `inspector_name`, `certificate_number`, `next_inspection_due`, `pass_fail`.
- An **insurance policy** needs `policy_number`, `insurer`, `coverage_amount`, `policy_start`, `policy_end`, `coverage_types`.
- An **inspection report** needs `inspector_id`, `findings` (a list of structured objects), `overall_rating`, `follow_up_required`, `follow_up_due`.

**PostgreSQL JSONB is a legitimate alternative** — Postgres can index and query into JSONB fairly well, and using it would mean one fewer moving part in this stack. It was not the choice here for a few concrete reasons:

- **Validation at the point of storage.** MongoDB isn't schema-*free* in this project — `backend/apps/compliance/mongo_models.py` defines a dataclass per document type, and every write is validated against the right one before it touches the database. A JSONB column gets no equivalent structural check from Postgres itself; that validation would have to live entirely in application code with nothing backing it up at the storage layer.
- **Schema evolution without migrations.** Adding a field to `InspectionReport` (or a fourth document type entirely) is a change in one Python file. The same change against a JSONB-blob design still needs *some* code to change, but a wide nullable-column design — the other common alternative — would mean an actual Postgres migration, and three document types' worth of columns living on one table, most of them NULL for any given row.
- **Independent evolution per type.** The three document types don't just have different fields today — they're expected to evolve independently over time (a new inspection standard adds fields to `InspectionReport` without touching `InsurancePolicy` at all). One shared JSONB column can technically hold anything, but nothing enforces that `FireSafetyCertificate` documents and `InsurancePolicy` documents stay shaped correctly as each evolves on its own schedule.

The trade-off, stated honestly: this costs a second database connection, a second thing to run and back up, and — the concrete limitation called out in `apps/compliance/serializers.py` — no shared transaction between the Postgres row and the Mongo document, so the two writes aren't atomic together. For a project already justifying its choices explicitly, that trade felt worth stating plainly rather than glossing over.

## Dual authentication

Two authentication schemes coexist, deliberately, because they protect two different surfaces with two different clients:

- **The DRF API** (`REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"]`, `backend/propertypulse/settings/base.py`) uses **JWT** exclusively (`djangorestframework-simplejwt`), appropriate for a stateless single-page app — the React frontend stores an access/refresh token pair and attaches `Authorization: Bearer <token>` to every request (`frontend/src/services/api.js`), with automatic silent refresh on expiry.
- **The Django admin** uses Django's own **session authentication with CSRF protection** — the standard, battle-tested pattern for a server-rendered surface with cookies. CSRF middleware is never disabled (a shortcut many tutorials take that this project deliberately avoids).

These don't overlap or interfere with each other: the DRF API's authentication classes don't include `SessionAuthentication`, and the admin doesn't go through DRF at all — it's plain Django views. A JWT compromised from the API surface grants no access to the admin, and vice versa. This is not an inconsistency to be resolved into one scheme; it's the correct pairing of auth model to client for each surface.

## Async background processing

Django itself is synchronous. Scanning every lease and compliance document for upcoming deadlines on every dashboard page load would make that page get slower in direct proportion to how much data a company has tracked — noticeable at a few hundred leases, a real problem at a few thousand.

Instead, `backend/tasks/deadline_scanner.py`'s `scan_for_expiring_deadlines` task runs on a schedule (Celery Beat, default daily at 8am UTC, configurable via `DEADLINE_SCAN_HOUR`/`DEADLINE_SCAN_MINUTE`), entirely outside the request/response cycle:

1. Queries PostgreSQL for leases and compliance documents expiring within `COMPLIANCE_DEADLINE_DAYS` (default 30).
2. Creates a `Notification` for each, **idempotently** — a partial unique constraint on `(lease, notification_type, expiry_cycle_date)` (and the equivalent for compliance documents) means running the scan twice, e.g. after a Celery retry, creates zero duplicate notifications. This is enforced at the database level, not just in application logic, so it holds even under concurrent scan attempts.
3. Refreshes a per-company Redis cache key (`dashboard:deadlines:{company_id}`) with a fresh summary.

Dashboard page loads (`GET /api/notifications/dashboard-summary/`) then read straight from that cache — a constant-time Redis lookup regardless of how many leases or documents exist.

## Security

- JWT authentication required on every DRF endpoint except login (`/api/accounts/token/`) and health (`/api/accounts/health/`).
- Django's session authentication and CSRF middleware are never disabled on the admin — a deliberate choice, not an oversight, even though disabling CSRF is a common tutorial shortcut.
- Row-level multi-tenant isolation enforced at the queryset level (`TenantAwareManager`), verified by an automated cross-tenant test wired into CI.
- File upload validation (`backend/core/validators.py`): a size limit (`MAX_UPLOAD_SIZE_MB`, default 10MB), and content-type checking via real byte-content sniffing (`python-magic`/`libmagic`) rather than trusting the filename extension or client-supplied `Content-Type` header — closing the "rename `evil.php` to `cert.pdf`" bypass class of attack. Filenames are sanitised (`sanitize_filename`) before being used to build an on-disk path, closing path-traversal via a crafted filename.
- Django's default HTML autoescaping and XSS protections are retained and not disabled — again, a deliberate choice; many tutorials disable these as a shortcut.
- Passwords hashed with Django's default PBKDF2 hasher (~260k SHA256 iterations as of Django 5.1), explicitly declared in `settings/base.py` rather than left implicit, with a documented upgrade path to Argon2 if desired.
- Secrets (database URL, JWT signing key, MongoDB URI) loaded from environment variables via `.env` files that are never committed — `.env.example` files are checked in instead, with placeholder values.

## Project structure

```
backend/
  propertypulse/    Django project config: settings, root urls, wsgi/asgi
  apps/              One Django app per domain: accounts, properties, tenants,
                      leases, compliance, maintenance, notifications
  core/               Shared infrastructure: TenantAwareManager, CompanyScoped
                      mixins, permissions, MongoDB client, upload validators
  tasks/             Celery app + the deadline-scanning scheduled task
  tests/             pytest/APITestCase suite, including the multi-tenancy test
frontend/
  src/components/    Reusable UI pieces
  src/pages/         One component per route
  src/hooks/         Data-fetching hooks (properties, leases, notifications, auth)
  src/services/      Axios client with JWT attach/refresh
  src/store/         Zustand auth store
.github/workflows/   CI: backend tests (incl. multi-tenancy) + frontend build
```

## Getting started

Requires Docker and Docker Compose. Nothing else needs to be installed locally.

```bash
git clone <this-repo> propertypulse
cd propertypulse
cp .env.example .env
cp backend/.env.example backend/.env
```

Edit both `.env` files and replace every `change-me-in-local-env` placeholder with a real value (any random string works for local development — see each file's comments for what each variable does). The two files' Postgres/Mongo credentials must match each other exactly (the root `.env` creates them, `backend/.env` connects with them — see the comments in each file).

```bash
docker compose up --build
```

This starts Postgres, MongoDB, Redis, the Django backend (running migrations automatically on startup), Celery worker, Celery Beat, and the React frontend.

- Frontend: http://localhost:5173
- API: http://localhost:8000/api/
- Django admin: http://localhost:8000/admin/

Create a superuser to access the admin and set up your first company:

```bash
docker compose exec backend python manage.py createsuperuser
```

Then, in the admin, create a `Company`, then a staff `User` with that company assigned and `role=staff`, and use that account to log into the React frontend at http://localhost:5173.

## Running tests

```bash
docker compose exec backend pytest -v
```

Runs the full suite, including `tests/test_multi_tenancy.py` — the same command CI runs on every push (`.github/workflows/ci.yml`).

## Environment variables

See `.env.example` (root — Docker Compose's own Postgres/Mongo bootstrap credentials) and `backend/.env.example` (everything the Django/Celery containers read) for the full list, with inline comments explaining each one.
