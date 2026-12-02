# Bid Compliance Verification Platform

**Smart India Hackathon 2026 · Problem Statement SIH26100**
Team **CodeStrix**, MIT World Peace University
Ministry of Petroleum and Natural Gas — Chennai Petroleum Corporation Limited

An AI-assisted decision-support layer that sits between **bid submission** and
**technical evaluation**. It reads a tender, reads a bidder's submission,
verifies each applicable eligibility and statutory requirement, and produces an
evidence-backed **compliance score**, **risk level** and **recommendation**.

> **The platform never qualifies or disqualifies a bidder.** Every verdict is
> shown as a recommendation. The final Approve / Reject / Seek Clarification
> action is taken by the Procurement Officer and written to an immutable audit
> trail.

---

## ⚠️ Data notice — read this first

Government portal responses in this project are **simulated**. The application
makes **no connection** to GeM, GSTN, Udyam, the Income Tax portal, MCA21,
EPFO, ESIC, DigiLocker, BIS, Startup India or NSIC.

This is not a shortcut we took — we checked. Every one of these sources gates
programmatic access behind a formal registration a student team cannot clear
in a hackathon timeline:

- **GSTN / PAN** have no public verification API at all. Access exists only
  through GSP (GST Suvidha Provider) empanelment or a Protean/NSDL bulk
  agreement — paid, business-to-business, weeks of approval.
- **Udyam** has no official API, full stop. Every "Udyam verification API" on
  the market is a commercial reseller sitting in front of the same portal.
- **DigiLocker** — the most accessible of the lot, with a genuine government
  API gateway (APISetu) and a documented Partner spec — still requires
  registering as an organisation with a **verified GSTN** before any
  credentials are issued. A student team has no GSTN to give it.

What is real is the *integration architecture*: every portal sits behind a
`PortalAdapter` with three modes — `mock` (seeded synthetic fixtures, the
default), `sandbox` (an officially provisioned sandbox URL, if one is ever
granted) and `live` (disabled, raises a clear "not configured" error). Swapping
in real access is a configuration change, not a rewrite — which is the point:
CPCL already holds the institutional standing (and, via SAP/GePNIC, likely
much of the access) this platform would need to go live; a student prototype
cannot and should not fake having it.

Every simulated value carries `"source": "SIMULATED"` in the API and a visible
**Simulated data** chip in the interface.

This is a hackathon prototype. It is **not** an official Government of India
system, and it uses no government emblem, seal or logo.

---

## Five-minute quickstart (Docker)

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/).
Nothing else — no Python, no Node.

```bash
git clone <your-repo-url> codestrix-bid-compliance
cd codestrix-bid-compliance

# 1. Create your environment file from the template
cp .env.example .env          # Windows PowerShell:  copy .env.example .env

# 2. Build and start everything (first run takes a few minutes)
docker compose up --build
```

When the logs settle, open:

| What | Address |
|---|---|
| Web application | http://localhost:5173 |
| API documentation (Swagger) | http://localhost:8000/docs |
| API health | http://localhost:8000/health |

The API container runs the migrations and seeds the demo data automatically, so
there is nothing else to do.

**Sign in with:**

| Role | Email | Password |
|---|---|---|
| Procurement Officer | `officer@demo.codestrix.in` | `Demo@2026` |
| Administrator | `admin@demo.codestrix.in` | `Demo@2026` |
| Auditor (read-only) | `viewer@demo.codestrix.in` | `Demo@2026` |

These are also listed on the login page with one-click fill buttons.

**To stop:** `Ctrl+C`, then `docker compose down`.
**To start over from an empty database:** `docker compose down -v`.

---

## No-Docker path

Useful if Docker will not start on your laptop. Uses SQLite instead of
PostgreSQL and runs jobs in-process instead of on Celery — the application
behaves identically, just with fewer moving parts.

### Backend

```bash
cd backend

python -m venv .venv
# macOS / Linux:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1

pip install -r requirements.txt

# Point at SQLite for this shell
# macOS / Linux:
export DATABASE_URL="sqlite:///./codestrix.db"
# Windows PowerShell:
$env:DATABASE_URL = "sqlite:///./codestrix.db"

alembic upgrade head          # create the schema
python -m seeds.run_seed      # load the demo data (safe to re-run)

uvicorn app.main:app --reload --port 8000
```

### Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to `http://localhost:8000`, so
no CORS configuration is needed for local development.

Optional, for the exact typography (the site works without it and falls back to
the system font):

```bash
node scripts/fetch-fonts.mjs
```

---

## Running the tests

```bash
cd backend
pytest                                  # all tests
pytest --cov=app --cov-report=term      # with coverage
ruff check .                            # lint
```

```bash
cd frontend
npm run lint
npm run build
```

---

## What exists today

Phase 1 is complete: the foundation runs, is seeded, is tested and is
deployable. Phases 2 to 4 build the pipeline on top of it.

| | Phase 1 | Phase 2 | Phase 3 | Phase 4 |
|---|---|---|---|---|
| Repository, Docker, CI | ✅ | | | |
| Database schema and migrations | ✅ | | | |
| Authentication and roles | ✅ | | | |
| Audit trail (writing) | ✅ | | | ✅ viewer |
| Seeded demo data | ✅ | ✅ documents | | |
| Health and readiness probes | ✅ | | | |
| Landing page and design system | ✅ | | | |
| Upload, classification, OCR, extraction | | ✅ | | |
| Document viewer with evidence highlights | | ✅ | | |
| Portal adapter layer (mock mode) | | ✅ | | |
| RAG indexing and cited LLM extraction | | | ✅ | |
| YAML rules engine | | | ✅ | |
| Scoring and risk classification | | | ✅ | |
| Tender requirement extraction and editor | | | ✅ | |
| Dashboard, bid detail, comparison view | | | | ✅ |
| Clarification desk and PDF report | | | | ✅ |
| Bidder pre-submission self-check | | | | ✅ |

---

## Architecture in brief

```
React (Vite) ──HTTP──> FastAPI ──> PostgreSQL
                          │
                          ├──> Celery worker ──> Redis
                          │        │
                          │        ├──> Extraction  (PyMuPDF, pdfplumber, OCR)
                          │        ├──> RAG         (sentence-transformers + Chroma)
                          │        ├──> Portals     (adapter layer, mock/sandbox/live)
                          │        ├──> Rules       (deterministic, YAML rule packs)
                          │        └──> Scoring     (weighted, pure arithmetic)
                          │
                          └──> Audit trail (append-only)
```

The division of labour matters and is enforced in code:

- **AI extracts and classifies.** It reads documents and returns facts with
  citations. It never produces a score.
- **Rules decide compliance.** A deterministic engine over versioned YAML turns
  facts into `PASS` / `FAIL` / `WARN` / `NOT_APPLICABLE` / `NEEDS_HUMAN_REVIEW`.
- **The officer decides qualification.** Always.

Any LLM answer that cannot point at retrieved evidence is rejected and
downgraded to human review. Any extracted field below the confidence threshold
becomes `NEEDS_HUMAN_REVIEW` rather than a guess.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full picture.

---

## Repository layout

```
codestrix-bid-compliance/
├── backend/
│   ├── app/
│   │   ├── api/routers/      FastAPI endpoints
│   │   ├── core/             config, logging, security, dependencies
│   │   ├── db/               engine, session, declarative base
│   │   ├── models/           SQLAlchemy models and the controlled vocabularies
│   │   ├── schemas/          Pydantic request/response bodies
│   │   ├── services/         extraction · rag · portals · rules · scoring
│   │   └── workers/          Celery app and tasks
│   ├── alembic/              migrations
│   ├── seeds/                synthetic demo data
│   └── tests/
├── frontend/
│   └── src/                  components · pages · auth · api client · i18n
├── docs/
├── scripts/
├── docker-compose.yml
└── .env.example
```

---

## Accessibility and compliance

Built to WCAG 2.1 AA and aligned with GIGW 3.0 patterns:

- Skip-to-content link and ARIA landmarks on every page
- Text resize to 200% without loss of content (A- / A / A+ control)
- High-contrast mode
- Bilingual interface (English / हिंदी)
- Visible focus indicators, never removed
- Status is always icon **and** text **and** colour — never colour alone
- `prefers-reduced-motion` respected
- Every chart is backed by an accessible data table

---

## Licence and attribution

Prototype developed for Smart India Hackathon 2026. All bidder names,
registration numbers and documents in this repository are synthetic and
fictitious. No government emblem, seal or logo is used.
