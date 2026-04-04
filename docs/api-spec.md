# API Specification

## Overview

This document describes the HTTP API exposed by the backend service. It covers base URL, authentication, common headers, major endpoints, pagination, error responses, and versioning expectations.

## Base URL

- Production / deployed base: https://api.example.com/
- Local development: http://localhost:5000/

Requests and examples below assume the base URL is applied to each path.

## Authentication

- The API uses bearer token authentication for protected endpoints.
- Include header: `Authorization: Bearer <token>`
- Tokens are issued by the `/auth/login` endpoint and may be short-lived; refresh via re-login (token refresh endpoint may be added later).

## Common Headers

- `Content-Type: application/json` for JSON payloads
- `Accept: application/json`

## Response Format

Successful responses return HTTP 2xx and a JSON body. Errors return an error object with an `error` key and an optional `details` field.

Example success:

{
	"data": { ... }
}

Example error:

{
	"error": "Invalid request",
	"details": { "field": "reason" }
}

## Endpoints (complete list)

Listed below are all application endpoints (paths and HTTP methods). Responses are intentionally omitted — see individual route handlers or service docs for payloads.

**Authentication (`/auth`)**
- `POST /auth/login`
- `GET|POST /auth/login` (renders login form / submits credentials)
- `GET|POST /auth/totp-verify`
- `GET /auth/totp-setup`
- `POST /auth/totp-enable`
- `GET|POST /auth/change-password`
- `POST|GET /auth/logout`
- `POST /auth/delete-account`

**Dashboard (`/`)**
- `GET /` (dashboard index)

**Admin (`/admin`)**
- `GET /admin/users`
- `GET|POST /admin/users/create`
- `GET /admin/users/<user_id>`
- `POST /admin/users/<user_id>/update`
- `POST /admin/users/<user_id>/reset-password`
- `POST /admin/users/<user_id>/unlock`
- `DELETE /admin/users/<user_id>`
- `GET /admin/users/<user_id>/sessions`
- `POST /admin/sessions/<session_id>/revoke`
- `GET /admin/roles`
- `GET|POST /admin/roles/create`
- `GET /admin/roles/<role_id>`
- `POST /admin/roles/<role_id>/permissions`
- `GET /admin/permissions/simulate`
- `POST /admin/permissions/simulate`
- `GET /admin/rollcall-reasons`
- `POST /admin/rollcall-reasons`
- `GET /admin/audit`

**Inspections (`/inspections`)**
- `GET /inspections/templates`
- `GET|POST /inspections/templates/create`
- `GET /inspections/templates/<template_id>`
- `POST /inspections/templates/<template_id>/versions`
- `GET /inspections/versions/<version_id>/items`
- `POST /inspections/versions/<version_id>/items`
- `DELETE /inspections/items/<item_id>`
- `POST /inspections/versions/<version_id>/publish`
- `GET /inspections/cycles`
- `GET|POST /inspections/cycles/create`
- `GET /inspections/records`
- `POST /inspections/records/start`
- `GET /inspections/records/<record_id>`
- `GET /inspections/records/<record_id>/conduct`
- `POST /inspections/records/<record_id>/items/<item_id>/score`
- `POST /inspections/records/<record_id>/finalize`
- `POST /inspections/records/<record_id>/reinspect`

**Clubs (`/clubs`)**
- `GET /clubs/`
- `GET|POST /clubs/create`
- `GET /clubs/<id>`
- `POST /clubs/<id>/update`
- `GET /clubs/<id>/departments`
- `POST /clubs/<id>/departments`
- `GET /clubs/<id>/blacklist`
- `POST /clubs/<id>/blacklist`
- `GET /clubs/<id>/members`

**Members (`/members`)**
- `GET /members/`
- `GET|POST /members/create`
- `GET /members/<id>`
- `POST /members/<id>/update`
- `POST /members/<id>/memberships`
- `POST /members/<id>/memberships/<membership_id>/confirm`
- `POST /members/<id>/memberships/<membership_id>/leave`
- `POST /members/<id>/tags`

**Risk (`/risk`)**
- `GET /risk/events`
- `GET|POST /risk/events/create`
- `GET /risk/events/<event_id>`
- `GET /risk/cases`
- `POST /risk/cases/create`
- `GET /risk/cases/<case_id>`
- `POST /risk/cases/<case_id>/transition`
- `POST /risk/cases/<case_id>/evidence`
- `GET /risk/cases/<case_id>/timeline`

**Reports (`/reports`)**
- `GET /reports/`
- `GET /reports/building-trends`
- `GET /reports/deficiencies`
- `GET /reports/floor-trends`
- `GET /reports/club-trends`
- `GET /reports/export/zip`
- `GET /reports/export/csv`
- `GET /reports/export/pdf`

**Remediation (`/remediation`)**
- `GET /remediation/`
- `GET /remediation/<task_id>`
- `POST /remediation/<task_id>/status`
- `POST /remediation/<task_id>/note`

**Platform (`/platform`)**
- `GET /platform/tenants`
- `GET|POST /platform/tenants/create`
- `GET /platform/tenants/<tenant_id>`
- `POST /platform/tenants/<tenant_id>/toggle`

**Roll-call (`/rollcall`)**
- `GET /rollcall/`
- `GET /rollcall/floor/<floor_id>`
- `POST /rollcall/floor/<floor_id>/submit`
- `GET /rollcall/history`

**Import / CSV (`/import`)**
- `GET /import/upload`
- `POST /import/preview`
- `POST /import/commit/<job_id>`
- `GET /import/history`
- `GET /import/export-members`
- `GET /import/export-clubs`

**Finance (`/finance`)**
- `GET /finance/`
- `GET|POST /finance/entry`
- `POST /finance/entry/<entry_id>/reverse`
- `GET /finance/invoices`
- `GET|POST /finance/invoices/create`

## Pagination

- Endpoints that return lists use `page` (1-based) and `per_page` query parameters.
- Responses include metadata: `total`, `page`, `per_page`, and `items` (or `data`).

## Errors and status codes

- `200` — OK
- `201` — Created
- `400` — Bad Request (validation errors returned in `details`)
- `401` — Unauthorized (missing/invalid token)
- `403` — Forbidden (RBAC/permissions)
- `404` — Not Found
- `500` — Internal Server Error (include correlation ID in logs)

## Versioning

- API versioning is currently implicit; if breaking changes are introduced, add a version prefix `/v1/`, `/v2/`, etc.

## Notes and next steps

- Add complete request/response examples for each endpoint when models are finalized.
- Document query parameters and allowed filters for list endpoints.

