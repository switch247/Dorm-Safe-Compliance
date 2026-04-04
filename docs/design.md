# Design Overview

## Purpose

This document summarizes the system design and architecture decisions for the backend service. It gives a high-level component map, key data flow, major modules, and important design decisions and trade-offs.

## Architecture (high level)

- The backend is a Python web application (Flask) organized into blueprints for domain areas: `auth`, `club`, `member`, `inspection`, `reporting`, etc.
- The app is served via WSGI (see `wsgi.py`) and is container-friendly (Dockerfile, docker-compose present).
- Primary components:
	- Web/API layer: Flask app and blueprints
	- Services layer: domain services (e.g., `auth_service`, `club_service`) that encapsulate business logic
	- Data layer: SQL database accessed via models and migrations
	- Middleware: auth, RBAC and tenant middlewares applied at request time
	- Static/templates: server-side rendered views and client assets

## Data and models

- Models live under `backend/models/`. Key entities include `member`, `club`, `inspection`, `remediation`, `risk`, and tenancy-related models.
- Migrations and seeding are handled in `backend/database/migrations.py` and `seed.py`.

## Services and responsibilities

- Each blueprint delegates to a corresponding service in `backend/services/` which performs validation, orchestration, and database operations.
- Cross-cutting concerns (encryption, auditing, sessions) are implemented in dedicated services.

## Security and multi-tenancy

- Authentication is token-based; RBAC is enforced via `permission_service` and middleware.
- Tenancy middleware ensures requests are scoped to the correct tenant context.

## Deployment and operational notes

- The project includes `Dockerfile` and `docker-compose.yml` for local and containerized deployment. Logs should include correlation IDs for tracing errors.

## Design decisions and trade-offs

- Server-side templates are used for admin and UI pages for faster iteration; APIs are available for SPA or external integrations.
- Business logic lives in services rather than views to keep handlers thin and testable.

## Next steps

- Add component diagrams (draw.io/Mermaid) and sequence diagrams for critical flows.
- Document data model fields and relations in a separate ER diagram file.

