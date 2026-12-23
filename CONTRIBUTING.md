# Contributing to Ariba Vulnerability Manager (AVM)

Thank you for your interest in contributing. This project is an authorized, tenant-scoped vulnerability management workspace. Read this guide fully before opening a pull request — it includes safety rules that are just as important as the code standards.

## Table of contents

- [Code of conduct](#code-of-conduct)
- [Getting started](#getting-started)
- [Project layout](#project-layout)
- [Development workflow](#development-workflow)
- [Testing requirements](#testing-requirements)
- [Documentation and API contract](#documentation-and-api-contract)
- [Safety rules (non-negotiable)](#safety-rules-non-negotiable)
- [Pull request checklist](#pull-request-checklist)
- [Reporting security issues](#reporting-security-issues)
- [License](#license)

## Code of conduct

Be respectful, constructive, and professional. Disagreements about technical direction belong in issues and pull requests with evidence, not personal attacks. Maintainers may close contributions that are hostile, spammy, or bypass the safety gates below.

## Getting started

### Prerequisites

| Tool | Version |
|:---|:---|
| Python | 3.12+ (development uses 3.14) |
| Node.js | 22+ (CI uses 22) |
| npm | comes with Node |
| Git | any recent version |

PostgreSQL and Docker are **not** required for local development — `DJANGO_DEBUG=true` uses SQLite.

### Backend setup

```sh
python -m pip install -r requirements.txt
cd backend
export DJANGO_DEBUG=true
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

API: `http://127.0.0.1:8000/` · Swagger: `http://127.0.0.1:8000/api/docs/`

### Frontend setup

In a second terminal, from the repository root:

```sh
cd frontend
npm install
npm run dev -- --hostname 127.0.0.1
```

App: `http://127.0.0.1:3000` (proxies `/api/*` to Django on `127.0.0.1:8000`; override with `AVM_API_ORIGIN`).

### First-run data

1. Create a superuser (above).
2. Open `http://127.0.0.1:8000/admin/` and create a **Tenant** and one active **Tenant membership** with role `admin` for your user.
3. Sign in from the frontend's sign-in link, set the tenant UUID in the toolbar (or leave blank if you have a single membership), and refresh.

Never commit real credentials, tokens, tenant data, or customer information.

## Project layout

```
backend/
  apps/core/          # Models, serializers, views, permissions, audit, tests
  config/             # Django settings, URLs, test settings
frontend/
  app/                # Next.js App Router pages (/, /assets, /assessments, …)
  components/         # AppShell, PlaceholderPage
  lib/api.ts          # Typed API client (assets, authorizations, CSRF)
docs/AVM/             # Product docs, API contract (openapi.yaml), architecture
.github/workflows/    # CI: backend tests + contract drift, frontend lint/build
DEV_TASKS.md          # Task board, decision log, and AI/developer work log
```

## Development workflow

1. **Read** [README.md](README.md), [DEV_TASKS.md](DEV_TASKS.md), and the relevant [docs/AVM/](docs/AVM/README.md) pages before writing code.
2. **Pick one task** from the DEV_TASKS board (or open an issue first for anything large). Keep one task ID per pull request.
3. **Branch** from `main`:
   ```sh
   git checkout -b fix/short-description
   ```
4. **Implement** following the existing code style — no new frameworks or dependencies without prior discussion in an issue.
5. **Test** locally (see below). Both backend and frontend checks must pass.
6. **Update docs and DEV_TASKS.md** in the same PR: mark the task status, append a work-log entry (use `not captured` for unknown AI model), and update the API contract if routes/serializers changed.
7. **Commit** with a clear message. This repo follows Conventional Commits:
   ```
   feat(api): add asset owner filter
   fix(frontend): correct CSRF token bootstrap
   docs: clarify tenant membership setup
   test(core): cover last-admin protection edge case
   ```
8. **Push and open a PR** against `main` using the template checklist below.

## Testing requirements

A pull request is not ready until **all** of these pass locally:

### Backend

```sh
cd backend
export DJANGO_DEBUG=true
python manage.py check
python manage.py test --settings=config.test_settings
```

- Add or extend tests for every behavior change (validation, permissions, tenant isolation, state transitions).
- If you changed models, verify migration parity:
  ```sh
  python manage.py makemigrations --check --dry-run
  ```
- If you changed routes or serializers, regenerate and commit the OpenAPI contract:
  ```sh
  python manage.py spectacular --file ../docs/AVM/openapi.yaml
  ```
  CI fails when the committed schema drifts from the code.

### Frontend

```sh
cd frontend
npm run lint      # tsc --noEmit
npm run build
```

- Type errors fail the build; fix them rather than suppressing with `any`.
- Keep the typed client in `lib/api.ts` in sync with the backend contract.

### Docs

- Keep links in Markdown files valid (CI and reviewers check them).
- Never document a route as implemented until code and tests prove it.

## Safety rules (non-negotiable)

These rules exist because this project controls real infrastructure scanning. Violations will be rejected regardless of code quality.

1. **No scan execution.** Never add a scanner invocation, worker, or command that touches a network target. Scan orchestration is tracked as `DEV-009` and stays `BLOCKED` until the security owner approves worker isolation, egress controls, and lab-only authorization (DEC-003).
2. **No wildcard scope.** Scope targets must remain explicit strings; the API rejects `*` wildcards. Do not weaken this validation.
3. **No tenant escape.** Tenant context comes only from the authenticated membership and the `X-Tenant-ID` header. Never accept a tenant identifier from a request body, and never skip the membership check.
4. **No self-approval.** Requesters must not be able to approve their own authorization requests. Do not remove or bypass this check (DEC-005).
5. **Preserve audit trails.** Mutations must keep writing append-only audit/authorization events. Do not make audit writes optional or best-effort.
6. **No secrets in the repo.** No passwords, API keys, private keys, real target lists, or vulnerability evidence in code, docs, commits, or tests. Use environment variables and `.env` (already gitignored).
7. **Do not claim OIDC.** Production identity is an open decision (DEC-002 / DEV-006). Session auth is the current prototype only.
8. **Debug-only conveniences stay debug-only.** Anonymous schema/Swagger access and localhost CSRF defaults must remain behind `DEBUG=True`.

If a change seems to require relaxing one of these rules, open an issue and mark it `BLOCKED` on the named decision — do not ship the relaxation.

## Pull request checklist

Before requesting review:

- [ ] `python manage.py check` passes
- [ ] `python manage.py test --settings=config.test_settings` passes (all tests, plus new ones for this change)
- [ ] `python manage.py makemigrations --check --dry-run` passes (if models changed)
- [ ] `docs/AVM/openapi.yaml` regenerated and committed (if API changed)
- [ ] `npm run lint` and `npm run build` pass in `frontend/`
- [ ] DEV_TASKS.md updated (task status + work-log entry with commit hash)
- [ ] README / docs updated when behavior or setup changed
- [ ] No secrets, credentials, or real target data included
- [ ] Safety rules above respected; no scanner or network-target code added
- [ ] PR description explains **what** changed, **why**, and how you **validated** it

Small, focused PRs review faster than large ones. If your change spans multiple task IDs, split it.

## Reporting security issues

Do **not** open a public issue for a security vulnerability.

- Email the maintainer listed in the repository's GitHub profile with a description, affected component, and reproduction steps.
- Allow reasonable time for a fix before any public disclosure.
- Valid reports include: tenant isolation bypass, authentication/CSRF flaws, privilege escalation between roles, audit-trail tampering, or any path that could lead to scan execution against an unapproved target.

## License

This repository is intended to be open source, but the license has not been chosen yet. Until the maintainer adds a `LICENSE` file, all rights are reserved by the copyright holder — you may view and discuss the code, but contributions are accepted under the understanding that the project will be released under the selected open-source license (MIT, Apache-2.0, or similar) once chosen. If you have a preference, comment on the license issue.
