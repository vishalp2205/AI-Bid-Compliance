# API

Interactive documentation is served by the running application:

- Swagger UI — `http://localhost:8000/docs`
- ReDoc — `http://localhost:8000/redoc`
- OpenAPI schema — `http://localhost:8000/openapi.json`

Everything below `/api/v1` requires a bearer token except `/auth/login` and
`/auth/demo-credentials`.

## System

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | none | Liveness. Never touches the database. Reports `portal_mode` and the simulated-data notice. |
| GET | `/ready` | none | Readiness. Checks the database; reports Redis without letting it block readiness. |

## Authentication

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/auth/login` | none | Exchange email and password for a JWT. Writes a `login` audit event. |
| GET | `/api/v1/auth/me` | bearer | The signed-in user. |
| GET | `/api/v1/auth/demo-credentials` | none | Seeded demo logins. Returns 404 when `ENVIRONMENT=production`. |

```bash
curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"officer@demo.codestrix.in","password":"Demo@2026"}'
```

## Roles

| Role | Read | Override a check | Record a decision | Edit rule packs |
|---|---|---|---|---|
| `viewer` | ✅ | ✗ | ✗ | ✗ |
| `officer` | ✅ | ✅ | ✅ | ✗ |
| `admin` | ✅ | ✅ | ✅ | ✅ |

## Arriving in later phases

- **Phase 2** — `/documents` (upload, classify, retag), `/portals/verify`
- **Phase 3** — `/tenders`, `/tenders/{id}/requirements`, `/rules`, `/bids/{id}/evaluate`
- **Phase 4** — `/bids`, `/bids/{id}/decision`, `/clarifications`, `/audit`, `/reports`
