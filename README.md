# Ariba Vulnerability Manager

Initial code implementation is starting from the V1 planning documents in [docs/AVM](docs/AVM/README.md).

See [DEV_TASKS.md](DEV_TASKS.md) for implementation status, next tasks, open decisions, and the AI/developer work log. Update it after each development session.

## Current implementation step

**Step 3 — Membership administration and audit:** Tenant-admin membership list/create/update, protection against removing the last active admin, and tenant-scoped read-only audit events for API mutations. Scanner execution, OIDC integration, and frontend are not implemented yet.

The selected packages follow the proposed stack from the project idea. Treat this as the initial implementation choice, not a final architecture approval.

## Backend quick start

Requirements: Python 3.12+ (the current development environment uses Python 3.14), install dependencies from `requirements.txt`, and provide PostgreSQL through `DATABASE_URL` for non-debug runs.

For local development set `DJANGO_DEBUG=true`. A development-only secret key will be generated per process unless `DJANGO_SECRET_KEY` is provided. For non-debug deployments, `DJANGO_SECRET_KEY`, `DATABASE_URL`, and `DJANGO_ALLOWED_HOSTS` are required. Never commit real secrets.

From the `backend/` directory:

```sh
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The API base path is `/api/v1/`. Asset endpoints require an authenticated Django session and an active tenant membership. If a user belongs to multiple tenants, send `X-Tenant-ID` with a tenant UUID for which they have an active membership. The server verifies membership and never accepts `tenant_id` from the asset request body.

Initial tenant and first administrator membership provisioning is superuser-only through Django admin. After that, tenant administrators use the versioned membership API. Authorization approvals record scope and approval evidence but do not start a scan.

## Tests

Run the backend tests with:

```sh
cd backend
python manage.py test --settings=config.test_settings
```

## API and security boundaries

The implementation covers tenant-scoped asset inventory, authorization workflow, membership administration, and read-only audit access. The API contract and remaining V1 operations are listed in [docs/AVM/API.md](docs/AVM/API.md). No scan worker or scanner command is exposed.

The generated OpenAPI 3.0.3 contract is checked in at [docs/AVM/openapi.yaml](docs/AVM/openapi.yaml). Staff users can view the schema at `/api/schema/` and Swagger UI at `/api/docs/`. CI regenerates the schema and checks it against the committed contract.