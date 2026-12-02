# Architecture

## 1. The product in one paragraph

A decision-support layer between **bid submission** and **technical
evaluation**. It ingests a tender document and a bidder's submission bundle,
extracts the applicable eligibility and statutory requirements, verifies each
against bidder documents and portal records, and produces an explainable
compliance score, risk level and evidence-backed recommendation. The
Procurement Officer decides; the system shows its working.

## 2. The rule that shapes everything else

> **AI extracts. Rules decide compliance. The officer decides qualification.**

This split is enforced in code, not just in documentation:

| Layer | May produce | May never produce |
|---|---|---|
| LLM / RAG | extracted facts, classifications, citations, draft text | a score, a risk level, a verdict |
| Rules engine | `PASS` / `FAIL` / `WARN` / `NOT_APPLICABLE` / `NEEDS_HUMAN_REVIEW`, a reason | a qualification decision |
| Scoring service | a weighted number and a risk band | a qualification decision |
| Procurement Officer | Qualify / Disqualify / Seek Clarification | — |

Two consequences follow directly:

- An LLM answer that cannot point at a retrieved chunk is **rejected** and the
  check becomes `NEEDS_HUMAN_REVIEW`. No unsourced assertion reaches the officer.
- An extracted field below the confidence threshold becomes
  `NEEDS_HUMAN_REVIEW` rather than being guessed.

## 3. Components

```
┌────────────────────┐        ┌─────────────────────────────────────────┐
│  React (Vite) SPA  │──HTTP─▶│  FastAPI                                 │
│  officer console   │        │   auth · tenders · bids · documents      │
└────────────────────┘        │   rules admin · audit · reports          │
                              └───────┬─────────────────────────┬────────┘
                                      │                         │
                              ┌───────▼────────┐        ┌───────▼────────┐
                              │  PostgreSQL 16 │        │ Celery worker  │
                              │  system of     │        │  (Redis broker)│
                              │  record        │        └───────┬────────┘
                              └────────────────┘                │
                                                ┌───────────────┼───────────────┐
                                                │               │               │
                                        ┌───────▼──────┐ ┌──────▼──────┐ ┌──────▼───────┐
                                        │  Extraction  │ │  RAG        │ │  Portals     │
                                        │  PyMuPDF     │ │  MiniLM +   │ │  adapter     │
                                        │  pdfplumber  │ │  ChromaDB   │ │  layer       │
                                        │  OCR         │ │  + LLM      │ │  mock/sbx/live│
                                        └───────┬──────┘ └──────┬──────┘ └──────┬───────┘
                                                └────────┬──────┴───────────────┘
                                                ┌────────▼────────┐   ┌──────────────┐
                                                │  Rules engine   │──▶│  Scoring     │
                                                │  YAML packs     │   │  weighted    │
                                                └─────────────────┘   └──────────────┘
```

## 4. The eight-stage pipeline

Persisted per bid as `Bid.stage`, and rendered as a stepper in the UI.

1. **Tender ingestion** — requirements extracted from the NIT/ATC into a
   `TenderRequirementSet`. Extraction is a *draft*: the officer edits anything
   before locking. Locking freezes the set so every bid on that tender is
   judged against identical criteria.
2. **Bid intake** — the submission bundle is classified per file with a
   confidence value. Unclassified files are flagged for manual tagging rather
   than being force-fitted into a type.
3. **Extraction** — OCR where a page has no text layer, field extraction per
   document type, normalisation, per-field confidence, and page + bbox
   provenance for every value.
4. **Portal verification** — the adapter layer checks registration numbers and
   returns status, validity window and the registered name and address for
   cross-matching.
5. **Rules evaluation** — YAML rules run over extracted facts plus portal
   results, emitting an outcome, a human-readable reason and evidence links.
6. **Scoring** — a weighted score in five categories, plus a risk band.
7. **Officer review** — evidence shown beside every check; overrides require a
   written justification.
8. **Decision and audit** — the officer records the decision; an append-only
   audit event and a verification report PDF are produced.

## 5. Provenance, end to end

Every value the officer sees can be traced back:

```
RuleResult.evidence_json
   └── [{ document_id, page, bbox, quoted_span }, { portal_verification_id }]
        └── ExtractedField (confidence, extractor, model_version)
             └── BidDocument (sha256, original_filename, page_count)
```

**On bounding boxes, honestly:** retrieval returns *chunks*, not coordinates. A
bbox is recovered by searching the LLM's `quoted_span` on the page with
PyMuPDF's `page.search_for()`. On OCR'd scans the quote is often approximate
and the search fails; in that case the bbox is left null and the viewer
highlights the whole page. Showing a box in the wrong place would be worse than
showing no box.

## 6. Portal Adapter Layer

One interface, twelve adapters, three modes.

```python
class PortalAdapter(Protocol):
    source: PortalSource
    def verify(self, payload: dict) -> VerificationResult: ...
```

| Mode | Behaviour |
|---|---|
| `mock` (default) | Reads seeded synthetic fixtures. Adds realistic latency and an occasional simulated timeout so the UI's failure paths are actually exercised. Every response carries `"source": "SIMULATED"`. |
| `sandbox` | Calls a configured sandbox base URL, if official access is ever provisioned. |
| `live` | Disabled. Raises a clear "not configured" error rather than pretending. |

Adapters: Udyam, GSTN, PAN, MCA21, EPFO, ESIC, Startup India, NSIC,
DigiLocker, BIS, Make in India, Debarment.

**Why no scraping.** Automating or logging into real government portals
requires formal API agreements and credentials, and scraping them would breach
their terms. The architecture is real and swappable; only the data source is
stubbed. That is also the honest answer to the judges' first question.

**Why not even the sandbox, then.** We looked at this concretely rather than
asserting it. GSTN and PAN have no public API at all — access is only via GSP
empanelment (GST) or a Protean/NSDL bulk-verification agreement (PAN), both
paid B2B relationships with weeks-long approval. Udyam has no official API
whatsoever; every product calling itself a "Udyam API" is a commercial
reseller in front of the same government portal. DigiLocker is the closest to
open — it has a real government API gateway (APISetu) with a documented
Partner specification — but registering as a partner organisation still
requires a **verified GSTN**, i.e. a registered business entity, before any
sandbox credentials are issued. A student team has none to offer. So the
`sandbox` mode exists and is wired correctly in `dispatch()`, but genuinely
cannot be exercised by this team in this timeframe — which is a statement
about institutional access, not about the code.

## 7. Re-evaluation policy

A bidder verified in a previous tender does **not** carry that verification
forward:

- `PortalVerification` rows belong to a **bid**, not to a bidder.
- Each carries `fetched_at` and `expires_at` (TTL from `PORTAL_CACHE_TTL_HOURS`),
  and the UI shows "last verified on" everywhere.
- PQ criteria, technical compliance, EMD/exemption and clarification handling
  are always re-evaluated per tender, whatever the bidder's history.

## 8. Scoring

Five weighted sub-scores: **Statutory**, **Tender PQ**, **Technical**,
**Financial instrument**, **Integrity**. Each is the weighted proportion of
satisfied checks in that category; `NOT_APPLICABLE` checks are excluded from
both numerator and denominator rather than counted as passes, `PASS` earns a
check's full weight, `WARN` earns half (a real concern, short of an outright
failure), `FAIL`/`NEEDS_HUMAN_REVIEW` earn nothing. The overall score is the
five category scores averaged, weighted by each category's own total
applicable weight. Implemented in `app/services/scoring/engine.py` (pure,
unit-tested) plus `app/services/scoring/service.py` (persists the result).

**Risk can disagree with the score, deliberately.** An active debarment or a
statutory hard-fail pins risk to `CRITICAL` however high the number is. The
reason is stored in `Score.risk_override_reason` and the UI explains the
discrepancy rather than hiding it — a bidder at 88% with an active debarment is
exactly the case an officer must not miss.

## 9. Audit trail

`AuditEvent` is append-only. There is no update path and no delete path in the
service layer. Each row records actor (id, email, role), action, entity,
previous value, new value, the rule pack version and model version in force,
IP and user agent. Actor email is denormalised so the trail survives a user
being deleted.

## 10. Security posture

- Bcrypt password hashing; JWT bearer tokens carrying `sub`, `role`, `iss`, `exp`.
- Role guards stated per route: `officer`, `admin`, `viewer`. Viewers cannot
  override a check or record a decision.
- Login returns an identical message for an unknown email and a wrong password,
  so the endpoint cannot enumerate accounts.
- Uploads: extension allowlist, size cap, filename sanitisation, SHA-256
  recorded, per-bid storage isolation, virus-scan hook (Phase 2).
- Unhandled exceptions are logged with a stack trace and returned to the client
  as a generic message.

## 11. Known limitations

Stated plainly because a prototype that hides them is worse than one that does not:

- Portal data is simulated. Production needs official API access.
- Bounding boxes degrade to page-level highlights on OCR'd scans.
- OCR quality on poor photocopies is the largest source of extraction error;
  those fields route to human review by design.
- The rules engine encodes CPCL-style criteria. Another CPSE would need its own
  rule pack — which is why rule packs are YAML and versioned, not code.

## 12. RAG, the rules engine and the AI recommendation engine (Phase 3)

This is the phase that answers the problem statement's core ask: a
compliance score, a risk level, and an AI-generated recommendation.

**Rules engine** (`app/services/rules/`). `pack.yaml` states, per `rule_key`,
whether a `FAIL` on it is a hard fail (see section 8) -- everything else
about a requirement (its label, weight, and parameters like a turnover
threshold) is tender-specific and lives on `TenderRequirement`, seeded per
tender. `evaluators.py` has one pure function per `rule_key`: statutory and
integrity checks (GST, PAN, Udyam, EPFO, ESIC, debarment) read the bid's
`PortalVerification` rows; tender-PQ, technical and financial checks
(turnover, past experience, solvency, local content, EMD) read
`ExtractedField` rows from the Phase 2 document pipeline, because no
government portal verifies those -- they are self-declared and evidenced by
an uploaded document. A rule that cannot be evaluated (portal not yet run, no
supporting document found) returns `NEEDS_HUMAN_REVIEW` rather than guessing;
an absence of evidence is itself a finding. `engine.py` orchestrates: builds
one context per bid from its portal/field/document rows, evaluates every
`TenderRequirement` on the tender, and upserts one `RuleResult` per rule_key
(re-running after a new document arrives updates existing rows rather than
duplicating them).

**RAG** (`app/services/rag/`). Chunks each bid document's extracted text
(reusing the Phase 2 `pdf_reader`) and indexes it for retrieval, used by the
recommendation engine to ground its narrative in the bidder's own paperwork.
Two backends, chosen automatically and demoted at runtime on any failure: a
local persistent ChromaDB collection when `requirements-ai.txt` is installed,
and a dependency-free term-overlap keyword retriever otherwise -- the same
graceful-degradation pattern as OCR (section on extraction) and the portal
adapters, so a machine without the 2GB AI extras installed still gets a
working, if less precise, retriever rather than a crash.

**AI recommendation engine** (`app/services/recommendation/`). The
*decision hint* (`qualify` / `disqualify` / `seek_clarification`) and the
*key concerns* list are computed deterministically from the same rule
results and score an officer can see on the dashboard -- the LLM never
decides a hard fail is a hard fail, it explains one. The *narrative*
paragraph is produced by a template composed directly from those facts
(always available, no network or key required) or, when
`LLM_RECORD_MODE`/`ANTHROPIC_API_KEY` allow it, by an Anthropic call grounded
with RAG-retrieved passages for the specific concerns raised. `record` mode
calls the API and saves a fixture keyed to the bid and its exact rule
outcomes; `replay` mode never touches the network and either finds that
fixture or falls back to the template -- the same "hosted API default with
recorded fixtures for a deterministic offline demo" decision made at the
start of the build (see the Phase 1 handoff). A missing package, missing key,
or network error at any point degrades to the template narrative rather than
failing the request. The result is stored in `AiRecommendation`, a table
kept structurally separate from `Score` (`Score`'s own docstring: "the LLM
never writes here"), and its `ai_suggested_decision` column is named to make
it impossible to confuse with the officer's actual, final `Bid.decision`.

**API**: `POST /bids/{id}/compliance/evaluate` (rules + scoring -- cheap,
re-run freely), `POST /bids/{id}/compliance/recommendation` (the slower LLM
step, not run implicitly), `GET /bids/{id}/compliance` (the combined
dashboard payload), `GET /rules/pack` (read-only view of the rule pack).
