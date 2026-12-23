# Ariba Vulnerability Manager

Initial code implementation is starting from the V1 planning documents in [docs/AVM](docs/AVM/README.md).

See [DEV_TASKS.md](DEV_TASKS.md) for implementation status, next tasks, open decisions, and the AI/developer work log. Update it after each development session.

## What it looks like

The workspace is a Next.js UI in front of the Django API. Everything is scoped to one tenant at a time, and scanning stays disabled — assessments are authorization records only.

**Overview** — which modules are available today and which are still planned:

![Workspace overview showing module status and the assessment workflow](images/avm-overview-desktop.png)

**Asset inventory** — summary cards, tenant selector, search/filters, and the registered-assets table. The screenshot shows the signed-out state; after signing in with an active tenant membership the same screen lists that tenant's assets with **Add asset** / edit actions:

![Asset inventory dashboard with metrics and session-required state](images/avm-assets-desktop.png)

**Assessments** — authorization requests with pending/approved counts, an explicit "Scan execution: Disabled" safety card, the request/review table, and the API-enforced review rules (explicit scope, no self-approval):

![Assessments screen with authorization request metrics and review rules](images/avm-assessments-desktop.png)

The same screen with the review rules panel (signed-out state — the table shows the session-required prompt until you sign in):

![Assessments screen showing session-required state and enforced review rules](images/dashboard.png)

The layout is responsive — the same screens on a mobile viewport:

| Asset inventory (mobile) | Assessments (mobile) |
|:---:|:---:|
| ![Asset inventory on mobile](images/avm-assets-mobile.png) | ![Assessments on mobile](images/avm-assessments-mobile.png) |

Other routes in the same shell: `/findings`, `/remediation`, `/integrations`, and `/settings` are honest placeholder pages until their backing features are built.

## Current implementation step

**Step 4 — Frontend prototype:** Responsive Next.js workspace with tenant-scoped asset inventory and authorization request/review screens. It uses Django session auth and a CSRF bootstrap; production OIDC and scanner execution are not implemented.

The selected packages follow the proposed stack from the project idea. Treat this as the initial implementation choice, not a final architecture approval.

## Backend quick start

Requirements: Python 3.12+ (the current development environment uses Python 3.14) and dependencies from `requirements.txt`. Local `DEBUG` mode uses SQLite and does not need Docker, PostgreSQL, or `DATABASE_URL`. Non-debug runs require PostgreSQL through `DATABASE_URL`.

For local development set `DJANGO_DEBUG=true`. A development-only secret key will be generated per process unless `DJANGO_SECRET_KEY` is provided. For non-debug deployments, `DJANGO_SECRET_KEY`, `DATABASE_URL`, and `DJANGO_ALLOWED_HOSTS` are required. Never commit real secrets.

From the repository root, start the API and local Swagger docs without Docker:

```sh
python -m pip install -r requirements.txt
cd backend
export DJANGO_DEBUG=true
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open Swagger UI at `http://127.0.0.1:8000/api/docs/` or the OpenAPI schema at `http://127.0.0.1:8000/api/schema/`. In local `DEBUG` mode these read-only documentation pages do not require login. API endpoints still require authentication and tenant membership. The API base path is `/api/v1/`. If a user belongs to multiple tenants, send `X-Tenant-ID` with a tenant UUID for which they have an active membership. The server verifies membership and never accepts `tenant_id` from the asset request body.

After creating a superuser, use Django admin at `http://127.0.0.1:8000/admin/` to create the initial tenant and its first active `admin` membership. Tenant administrators can then manage additional memberships through the API. Authorization approvals record scope and approval evidence but do not start a scan.

## Tests

Run the backend tests with:

```sh
cd backend
python manage.py test --settings=config.test_settings
```

## API and security boundaries

The implementation covers tenant-scoped asset inventory, authorization workflow, membership administration, and read-only audit access. The API contract and remaining V1 operations are listed in [docs/AVM/API.md](docs/AVM/API.md). No scan worker or scanner command is exposed.

The generated OpenAPI 3.0.3 contract is checked in at [docs/AVM/openapi.yaml](docs/AVM/openapi.yaml). With `DJANGO_DEBUG=true`, the read-only schema at `/api/schema/` and Swagger UI at `/api/docs/` are available without login for local development. In non-debug environments, staff authentication is required. CI regenerates the schema and checks it against the committed contract.

## Frontend prototype

The React/TypeScript workspace runs on port `3000` and proxies `/api/*` to Django at `127.0.0.1:8000`. It includes asset management and authorization request/review workflows; approvals do not start a scan. Start it from the `frontend/` directory in a second terminal:

```sh
npm install
npm run dev -- --hostname 127.0.0.1
```

Open `http://127.0.0.1:3000`. Sign into Django admin from the UI's sign-in link after the backend superuser and initial tenant membership have been created, then return and refresh. OIDC is not configured. For a different backend origin, set `AVM_API_ORIGIN` before starting Next.js. Local DEBUG settings trust the two localhost frontend origins; production origins must be explicitly configured and must not use DEBUG mode.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, testing requirements, and safety rules before opening a pull request.

## License

This project is open source. The license will be added once the maintainer selects one (see [CONTRIBUTING.md](CONTRIBUTING.md) § License).