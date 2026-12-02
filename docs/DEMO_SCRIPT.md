# Eight-minute demo script

Written for the SIH presentation. Each beat maps to a claim in the deck. Times
are cumulative.

> **Before you start.** `docker compose up` and confirm
> http://localhost:8000/health returns `"status": "ok"`. Have the login page
> open at http://localhost:5173/login. Set `LLM_RECORD_MODE=replay` so the demo
> never waits on a network call.

---

## 0:00 — 0:45 · The problem, in the officer's words

Open the landing page.

> "A CPCL procurement officer evaluating one tender checks twelve categories of
> compliance across as many government portals, for every bidder. Udyam, GST
> and its filing history, PAN and income tax, MCA21, EPFO, ESIC, Startup India,
> NSIC, OEM authorisation, DigiLocker, Make in India local content, BIS and
> test reports, and debarment. It is document-intensive, it is repetitive, and
> it is where inconsistencies creep in."

Point at the twelve-area grid. Do not read it out.

## 0:45 — 1:30 · What we built, and what we did not

> "We built a verification and decision-support layer. It does not decide.
> It produces a recommendation with evidence attached, and the officer decides."

Point at the "Decision authority" panel on the right of the hero. Then point at
the data notice at the bottom of the page.

> "And we will say this before you ask: portal responses here are simulated.
> The adapter architecture is real — mock, sandbox and live modes behind one
> interface — but we checked what real access would actually take. GSTN and
> PAN have no public API at all; Udyam has no official API either, only paid
> resellers sitting in front of the same portal. DigiLocker comes closest — it
> has a genuine government API gateway — but even registering as a partner
> requires a verified GST number, which means a registered business, not a
> student team. What we can show is that the seam is in the right place, ready
> for CPCL to plug real access into the day it has it."

## 1:30 — 2:15 · Sign in and orient

Log in as **officer@demo.codestrix.in** using the one-click Fill button.

> "Three roles: officer, administrator, and a read-only auditor. A viewer can
> see everything and change nothing — no overrides, no decisions."

## 2:15 — 3:30 · A tender, and where the criteria come from

Open **CPCL/2026/EQ/0417** — heat exchangers for CDU-III.

> "The system read the NIT and proposed thirteen checkable requirements:
> turnover, past experience, solvency, BIS licence, NABL test report, fifty
> per cent local content, EMD, and the statutory set. Note that this is a
> *draft*. The officer edits anything before locking the tender — extraction
> is a proposal, not gospel. Once locked, every bidder on this tender is
> judged against exactly the same criteria."

## 3:30 — 5:00 · The clean bid, and the evidence trail

Open **Kaveri Process Equipments Private Limited**.

> "Score 94, risk Low. But the score is not the point — this is."

Expand a check. Show the reason, the citation, and the highlighted page.

> "Every check shows its verdict, a reason in plain English, and the exact page
> and passage the value came from. The officer verifies the finding, not the
> claim. And where the model could not point to a source, the check says
> 'needs human review' rather than guessing."

## 5:00 — 6:15 · The three failure modes

Move quickly through three bids on the same tender.

**Vaigai Fabricators — borderline.**
> "GSTR-3B missing for two periods, and average turnover about eight per cent
> short. Neither is fraud. Both need a clarification, and the system drafts one."

**Thamirabarani Valves — mismatch.**
> "The Udyam record is in the old trading name; the PAN carries the new one.
> A human eye reads past this in a hurry. The system flags it as a mismatch,
> not a failure, and asks for a name-change document."

**Coromandel Heavy Fabrication — critical.**
> "Here is the case that matters. Compliance score 88. Risk: Critical."

Pause on this screen.

> "The score and the risk disagree, and the system explains why: an active
> debarment recorded by another CPSE. A hard fail pins risk to Critical no
> matter how good the rest of the file looks. This is the bid a tired evaluator
> approves at 6 p.m."

## 6:15 — 7:00 · The officer decides

Record a decision with a justification.

> "Approve, reject, or seek clarification — with a reason, always. The
> recommendation was ours; the decision is the officer's, and the trail records
> both."

Open the audit trail.

> "Every event: who, what, when, the previous value, the new value, and the
> version of the rule pack and the model that produced it. Reproducible six
> months later in front of an auditor."

## 7:00 — 8:00 · Close

> "Sixty to eighty per cent less verification effort, standardised across
> CPSEs, and fully auditable. The architecture is production-shaped — the only
> thing standing between this and a live deployment is portal API access.
> Everything else, including the audit trail an auditor would actually accept,
> is built."

---

# Likely judge questions

**"Are you connected to the real portals?"**
No, and we would not claim to be. Automating government portals needs formal
API agreements and credentials. Every portal sits behind an adapter with mock,
sandbox and live modes; mock is the default and every simulated value is
labelled in the UI and carries `"source": "SIMULATED"` in the API. Production
deployment is a configuration change plus an API agreement through CPCL/NIC.

**"Why didn't you at least integrate one real API, like DigiLocker?"**
We looked into exactly that. GSTN and PAN have no public verification API —
access is only through GSP empanelment or a Protean/NSDL bulk agreement, both
paid business relationships with weeks of approval. Udyam has no official API
at all; the "Udyam APIs" on the market are commercial resellers, not
government access. DigiLocker is the one with a real government gateway
(APISetu) and a documented partner spec, so we checked its onboarding — and
registration requires a verified GSTN, meaning a registered business entity.
We don't have one. That's not a corner we cut; it's the same wall any company
without an existing GST registration hits, which is exactly why the adapter
layer treats "real access" as a configuration change rather than something we
tried to fake.

**"What if the AI is wrong?"**
Three defences. First, the LLM never scores — it extracts facts with citations,
and a deterministic rules engine computes the verdict, so a hallucinated
sentence cannot become a compliance decision. Second, any answer without
retrievable evidence is rejected and downgraded to human review. Third, any
extracted field below the confidence threshold routes to human review instead
of being guessed. And the officer sees the source page for every value.

**"How is this auditable?"**
Append-only audit events. No update path, no delete path. Each row records the
actor, the action, the before and after values, and the rule pack and model
versions in force at that moment. Rule packs are versioned YAML, so a decision
made in March can be replayed against March's rules.

**"Why is a human still needed?"**
Because qualification is a statutory responsibility that belongs to a named
officer, and because the interesting cases are genuinely ambiguous — a name
mismatch after a company converts from a partnership is not fraud. The system's
job is to bring the officer the right twenty seconds of a four-hundred-page
file, not to replace the officer's judgement.

**"How does this scale across CPSEs?"**
The statutory rules are common; the tender-specific criteria are not. That is
why rule packs are versioned YAML, editable by an administrator with a dry-run
preview, rather than code. A new CPSE writes its own pack; the engine, the
adapters and the audit trail are unchanged.

**"What is the hardest part technically?"**
Provenance on scanned documents. Retrieval gives you chunks, not coordinates.
We recover a bounding box by searching the quoted span on the page, and on poor
OCR that search fails — so we degrade to a page-level highlight rather than
draw a box in the wrong place.

**"What would you do with three more months?"**
Real sandbox integration with one portal end to end, a trained document
classifier instead of a heuristic one, and a validation study against a set of
historically evaluated tenders to put a number on the error rate. Right now we
can show the mechanism; we cannot yet show the accuracy.
