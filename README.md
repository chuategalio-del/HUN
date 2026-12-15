# HUN — Hypothetical Universe Network

HUN is an AI-first creation and operations platform with two deliberately separated spaces:

- **HUN Open** — customer-facing products and services.
- **HUN Closed** — private Founder control plane and internal AI workspace.

The initial foundation is a secure, modular monorepo. It is intentionally a starter platform, not yet an autonomous production system.

## Technology

| Layer | Choice |
|---|---|
| Web | Next.js App Router + TypeScript |
| API | Python + FastAPI |
| Data | PostgreSQL |
| Cache / queue foundation | Redis |
| Packaging | Docker Compose / Docker |
| Source control | GitHub |
| Initial hosting target | Railway |

## Repository layout

```text
apps/
  web/                 Next.js customer and Founder interface
services/
  api/                 FastAPI backend
infra/
  docker/               Container configuration
docker-compose.yml
.env.example
```

## Local development

1. Copy `.env.example` to `.env` and set a strong `FOUNDER_BOOTSTRAP_TOKEN`.
2. Run `docker compose up --build`.
3. Web: http://localhost:3000
4. API health: http://localhost:8000/health
5. API docs: http://localhost:8000/docs

## Security baseline

- Open and Closed surfaces are separate routes and must be protected by server-side authorization before production.
- Never expose secrets through `NEXT_PUBLIC_*` variables.
- Do not enable arbitrary shell execution or unrestricted autonomous deployment in the first release.
- Production secrets must be configured in the hosting provider, not committed to Git.
- Add audit logging, backups, rate limits, and explicit approval gates before connecting customer data or paid infrastructure.

## Status

Foundation scaffold: initial implementation. Authentication, persistent domain models, AI provider adapters, background workers, and production deployment hardening are subsequent milestones.
