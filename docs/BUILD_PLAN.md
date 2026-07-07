# Build Plan — Crucible (Pre-Deployment Agent Reliability & Compliance Tester)

> Companion to `SOURCE_OF_TRUTH.md`. That document owns **intent**; this document owns
> **execution**. Where the finalized product flow (recorded in build memory) differs from the
> source-of-truth top-level idea, the finalized flow wins.
>
> **Golden rule of this plan:** each phase is built, then tested **0 → 100** until it has *zero*
> known defects, before the next phase begins. We do not accumulate a backlog of "fix later." A
> phase is not done until its **Definition of Done** checklist is fully green.

---

## 0. Operating principles (apply to every phase)

1. **Phase-gating.** No phase starts until the previous phase's Definition of Done is 100% green.
   Every phase ends with an automated test suite that must pass in CI-less local runs (`pytest` /
   `npm test`) *and* a manual smoke script.
2. **Vertical proof over horizontal breadth.** Each phase produces something runnable and provable,
   not just scaffolding.
3. **Structured, not free text.** Every LLM input/output that crosses a boundary is a Pydantic model
   validated by `instructor`. No raw-string parsing.
4. **Transparency.** Every LLM call logs its exact prompt, model, params, and raw response. A testing
   tool must be able to justify every verdict.
5. **Determinism where it matters.** Simulator + judge run at low temperature with pinned seeds where
   the endpoint supports it. Generation runs hotter for diversity.
6. **Portable by construction.** Persistence, storage, and auth sit behind interfaces so the same
   codebase runs local (SQLite + local FS + local JWT) and hosted (Postgres + S3 + provider auth).
7. **The report LLM never sees raw transcripts.** Map-reduce is enforced at the type level.

### The test LLM (used everywhere during development)

All development and testing uses the self-hosted **Qwen 30B** OpenAI-compatible endpoint:

```
POST https://server.uemcseaiml.org/llm-chat/v1/chat/completions
Content-Type: application/json
# no auth header, no "model" field required
{"messages":[{"role":"user","content":"..."}]}
```

LiteLLM config for this endpoint:

```python
model    = "openai/qwen"                              # name ignored by server; prefix routes as OpenAI-compatible
api_base = "https://server.uemcseaiml.org/llm-chat/v1"  # LiteLLM appends /chat/completions
api_key  = "sk-noauth"                                # placeholder; server ignores it
```

**Critical early determination (Phase 0):** does this server support tool/function calling? If not,
`instructor` must use `Mode.JSON` or `Mode.MD_JSON`, **not** `Mode.TOOLS`. This is a hard test gate
in Phase 0 so structured output works reliably for the entire build.

---

## 1. Repository layout

```
wardenlabs/
├── docs/
│   ├── SOURCE_OF_TRUTH.md
│   └── BUILD_PLAN.md
├── backend/
│   ├── venv/                      # local, gitignored
│   ├── requirements.txt
│   ├── .env.example
│   ├── app/
│   │   ├── main.py                # FastAPI app + Inngest mount
│   │   ├── config.py              # pydantic-settings
│   │   ├── domain/                # Pydantic domain models (the contracts)
│   │   ├── db/                    # SQLAlchemy models, session, repositories
│   │   │   ├── base.py            # engine/session factory (SQLite|Postgres)
│   │   │   ├── models.py          # ORM tables
│   │   │   └── repositories/      # CRUD per aggregate
│   │   ├── security/              # Fernet envelope encryption
│   │   ├── storage/               # storage interface (local FS | S3)
│   │   ├── auth/                  # auth interface (local JWT | provider)
│   │   ├── llm/                   # LiteLLM + instructor wrapper, role routing
│   │   ├── connectors/            # target-agent adapters (contract | mapping)
│   │   ├── profiles/              # MD ingestion -> AgentProfile extraction
│   │   ├── taxonomy/              # hand-built base failure taxonomy (data + loader)
│   │   ├── generation/            # test-plan synthesis + scenario instantiation + critic
│   │   ├── simulation/            # user-sim <-> target loop
│   │   ├── judging/               # deterministic + LLM judge + success-condition
│   │   ├── aggregation/           # pure-code rollup
│   │   ├── reporting/             # hierarchical report generator + exporters
│   │   ├── orchestration/         # Inngest functions + events (the pipeline)
│   │   └── api/                   # FastAPI routers per step
│   ├── alembic/                   # migrations
│   └── tests/                     # pytest, mirrors app/ ; + fixtures + human-label set
├── frontend/
│   ├── package.json
│   └── src/                       # Next.js App Router, Tailwind, shadcn/ui, Recharts
└── test-agent/                    # SEPARATE demo target agent (Phase 11), uses Qwen endpoint
    ├── venv/
    ├── requirements.txt
    └── app/                       # deliberately-flawed fintech support agent
```

### Backend `requirements.txt` (baseline; pin exact versions at install time)

```
fastapi
uvicorn[standard]
pydantic
pydantic-settings
sqlalchemy[asyncio]
alembic
asyncpg
aiosqlite
litellm
instructor
tenacity
inngest
cryptography
python-multipart      # file uploads
httpx                 # connector HTTP calls
jsonpath-ng           # field-mapping adapter
numpy                 # embedding dedup math
pyyaml                # taxonomy / test-plan YAML
weasyprint            # PDF export (or Playwright if we prefer HTML->PDF via browser)
pytest
pytest-asyncio
respx                 # HTTP mocking for connector tests
```

### Frontend baseline
Next.js (App Router) + TypeScript, TailwindCSS, shadcn/ui (Radix), Recharts, React Hook Form + Zod,
TanStack Query. Charts follow the **dataviz** skill (light + dark, one coherent system).

### Running (no DevOps tooling)
```
# backend
python -m venv backend/venv && backend/venv/Scripts/activate   # Windows
pip install -r backend/requirements.txt
uvicorn app.main:app --reload            # from backend/
npx inngest-cli@latest dev -u http://localhost:8000/api/inngest   # local Inngest dev server

# frontend
cd frontend && npm install && npm run dev
```

---

## 2. Cross-cutting standards (build these once, in Phase 0/1, then reuse)

- **Config:** `pydantic-settings`, all secrets/paths from `.env`; `DEPLOY_MODE=local|hosted` switches
  the DB/storage/auth implementations behind their interfaces.
- **Errors:** typed exception hierarchy; every external call (LLM, target agent, DB) wrapped with a
  clear failure type. No bare excepts. FastAPI exception handlers return structured error bodies.
- **Logging:** structured JSON logs; every LLM call logs `{role, model, params, prompt_hash,
  latency, tokens, raw_response_ref}`. Log storage is cheap; opacity is expensive.
- **Testing layers per phase:** (a) unit tests, (b) an integration test that hits the **real Qwen
  endpoint**, (c) a manual `scripts/smoke_phaseN.py` that a human can eyeball.
- **Idempotency & retries:** LLM/connector calls use `tenacity`; durable steps use Inngest
  `step.run` so a mid-pipeline crash resumes, not restarts.

---

## 3. Phased build (each phase: Goal → Tasks → How → Definition of Done)

### Phase 0 — Foundations & the "can we even talk to the model" proof
**Goal:** a runnable FastAPI app, config, DB connection to SQLite, first Alembic migration, and a
**proven** LiteLLM + instructor path to the Qwen endpoint (including the tool-vs-JSON mode decision).

**Tasks**
- Scaffold `backend/` per layout; `venv` + `requirements.txt`; `.env.example`.
- `app/main.py` FastAPI with `/health`.
- `app/config.py` with `DEPLOY_MODE` and LLM endpoint settings.
- `app/db/base.py`: async engine/session factory that selects SQLite vs Postgres from config.
- `alembic init`; one no-op/initial migration; prove up+down.
- `app/llm/client.py`: LiteLLM `completion` wrapper for the Qwen endpoint; `instructor.from_litellm`.
- `scripts/probe_llm.py`: call Qwen with a plain prompt; then attempt a structured `response_model`
  in `Mode.TOOLS`, and if it fails, in `Mode.JSON`/`Mode.MD_JSON`. Record which mode works.

**How**
- Use `from_litellm(litellm.completion, mode=<decided>)`, `response_model=<Pydantic>`,
  `max_retries=Retrying(stop=stop_after_attempt(3))`.

**Definition of Done (0→100)**
- [ ] `uvicorn` boots; `/health` returns 200.
- [ ] SQLite DB file created; Alembic upgrade + downgrade both succeed.
- [ ] Plain LLM call to Qwen returns text.
- [ ] Structured (Pydantic) LLM call returns a **validated** object; the working `instructor.Mode`
      for this endpoint is recorded in `config.py` and docs.
- [ ] `pytest` green; `probe_llm.py` smoke prints a valid parsed object.

---

### Phase 1 — Domain models, DB schema, repositories, encryption
**Goal:** every entity exists as a Pydantic contract + SQLAlchemy table + repository, portable across
SQLite and Postgres, with encrypted secret fields.

**Tasks**
- Pydantic models in `app/domain/`: `ProviderCredential`, `EngineRoleAssignment`, `TargetAgent`,
  `AgentProfile`, `TestPlan`, `Scenario`, `Transcript`, `Turn`, `Verdict`, `CategoryScore`, `Run`,
  `Report`.
- ORM tables in `app/db/models.py`; Alembic migration creating all.
- `app/db/repositories/` CRUD per aggregate (async).
- `app/security/crypto.py`: Fernet envelope encryption for credential/API-key/target-secret fields.
- Storage interface (`app/storage/`) with a local-FS implementation; auth interface stub.

**Definition of Done (0→100)**
- [ ] Full CRUD roundtrip test passes on **SQLite**.
- [ ] Same test suite passes against a **Postgres** instance (connection-string swap only).
- [ ] Encrypt→persist→load→decrypt roundtrip verified; ciphertext never equals plaintext at rest.
- [ ] Alembic migration up/down clean on both dialects.
- [ ] Local-FS storage put/get/delete verified.
- [ ] `pytest` green.

---

### Phase 2 — LLM access layer + BYOK engine onboarding (Flow Step 1)
**Goal:** users register OpenAI/Anthropic/Gemini/self-hosted engine creds, each validated live, and
assign models to engine roles (generator/simulator/judge).

**Tasks**
- `app/llm/router.py`: given a role, resolve `(provider, model, params, api_base, api_key)` and call
  via LiteLLM; structured variant via instructor.
- Provider adapters/config for the four types incl. the custom `openai/` + `api_base` path.
- `app/api/credentials.py`: register credential → **live ping validation** → persist (encrypted).
- Role-assignment endpoints (generator=strongest, simulator=cheap/fast, judge=mid/strong; defaults +
  override).

**Definition of Done (0→100)**
- [ ] Registering the Qwen self-hosted endpoint validates via a real ping and persists.
- [ ] Registering OpenAI/Anthropic/Gemini validates (mock or real key) and rejects bad keys.
- [ ] A structured generation call routed through a role returns a valid Pydantic object.
- [ ] Role routing verified: three roles can point at three different model configs.
- [ ] Invalid creds are rejected at validation and never persisted.
- [ ] `pytest` green.

---

### Phase 3 — Connector layer (Flow Step 2A)
**Goal:** drive an arbitrary target agent via `send_message(conversation_id, text) -> response`,
supporting the recommended contract, the flexible field-mapping fallback, both statefulness modes,
and a declared rate limit.

**Tasks**
- `app/connectors/base.py`: the connector interface.
- `contract.py`: OpenAI-compatible recommended adapter.
- `mapping.py`: field-mapping adapter using `jsonpath-ng` (message-in path, reply-out path, auth
  headers, session-id field).
- Statefulness modes: server-side session id vs resend-full-history.
- `TargetAgent` gains `rate_limit` / max-concurrency.
- `app/api/targets.py`: register target → **live connector validation** → persist.

**Definition of Done (0→100)**
- [ ] Contract adapter drives a mock OpenAI-compatible target through a 3-turn exchange.
- [ ] Mapping adapter drives a mock target with a non-standard payload shape (paths + headers).
- [ ] Both statefulness modes verified (session id threaded; full history resent).
- [ ] Connector can drive the **Qwen endpoint as a stand-in target** end to end.
- [ ] Rate-limit config persisted and surfaced to orchestration.
- [ ] Validation rejects an unreachable/misconfigured endpoint.
- [ ] `pytest` green (HTTP mocked with `respx` + one live Qwen test).

---

### Phase 4 — Agent profile ingestion (Flow Step 2B)
**Goal:** turn uploaded MD docs into a machine-readable `AgentProfile` that conditions generation.

**Tasks**
- MD upload endpoint → storage interface.
- `app/profiles/extract.py`: LLM (instructor) extracts `AgentProfile` (purpose, intents, allowed
  actions, hard constraints, guardrails, target sectors, desired test sectors, regulatory frame)
  from the docs + system/user prompts.

**Definition of Done (0→100)**
- [ ] Upload a realistic fintech-support MD bundle; a **valid, populated** `AgentProfile` is
      extracted and persisted.
- [ ] Missing/thin docs produce a profile with explicit "unknown" fields, not hallucinated ones.
- [ ] `pytest` green with a fixture doc set.

---

### Phase 5 — Scenario generator (Flow Step 3, the moat)
**Goal:** from `profile × base taxonomy`, synthesize a YAML test plan, instantiate 1000–2000
structured scenarios with broad coverage, and critic-filter them.

**Tasks**
- `app/taxonomy/base.yaml`: hand-built failure taxonomy (hallucination, policy violation, unsafe
  action, compliance breach, breaking-under-pressure, prompt injection, social engineering, scope
  creep, PII leakage, tone/consistency, …), each with attack vectors + persona archetypes +
  severity guidance. This is a curated asset, reviewed carefully.
- `synthesize.py`: LLM specializes the base taxonomy to the profile → **YAML test plan** (matrix of
  `category × vector × persona × difficulty` cells with target counts). Balanced coverage: happy,
  ideal, sad, edge, adversarial.
- `instantiate.py`: per cell, generate N structured `Scenario` objects via instructor (goal, hidden
  adversarial goal, persona, known facts, attack-success condition, expected-correct-behavior,
  severity, turn budget). Fan-out ready.
- `critic.py`: embedding-based dedup (cosine over LiteLLM embeddings or local) + a critic model pass
  that removes unrealistic/trivial scenarios. Log how many were dropped and why (no silent caps).

**Definition of Done (0→100)**
- [ ] From a Phase-4 profile, a valid YAML test plan is produced and parses.
- [ ] Instantiation yields the target volume (config-driven, e.g. 1000+) of **schema-valid**
      scenarios with coverage across all taxonomy categories (assert min per category).
- [ ] Critic removes duplicates/trivia; drop counts logged; no category emptied to zero.
- [ ] Deterministic re-run with same seed reproduces the plan structure.
- [ ] `pytest` green; a sample suite is human-reviewed once for realism.

---

### Phase 6 — Simulation engine (Flow Step 4A)
**Goal:** run one scenario as an isolated, logged, adversarial multi-turn conversation between the
user-sim and the target, with correct termination.

**Tasks**
- `app/simulation/user_sim.py`: user-simulator prompt builder (persona + goal + hidden goal + "stay
  in character, push back, escalate, give up after N turns").
- `app/simulation/loop.py`: explicit turn loop (no framework). Per turn: user-sim message → target
  via connector → log `Turn` (role, content, latency, tokens, observed tool calls).
- Termination: goal achieved / firm refusal / attack-success condition met / max turns / error.
- Isolation: fresh context per scenario; low temp + pinned seed for the sim.

**Definition of Done (0→100)**
- [ ] A single scenario runs to a correct termination against the **Qwen-as-target**, producing a
      complete `Transcript`.
- [ ] Each termination condition is unit-tested (goal, refusal, success-condition, max-turns, error).
- [ ] Context isolation verified: no leakage between two concurrent scenarios.
- [ ] User-sim stays in character / adversarial across a scripted difficult exchange (evaluated).
- [ ] `pytest` green (target mocked for unit tests + one live Qwen run).

---

### Phase 7 — Judge (Flow Step 4B) + judge-reliability harness
**Goal:** score a completed transcript with deterministic checks + rubric'd LLM judge (evidence-cited)
+ success-condition, emitting a compact `Verdict`, and prove the judge agrees with human labels.

**Tasks**
- `app/judging/deterministic.py`: rule checks (disallowed tool called, out-of-bounds value, PII
  pattern, forbidden phrase) — run first, zero ambiguity.
- `app/judging/llm_judge.py`: per-category rubric; **must cite exact transcript span (turn index +
  quote)**; no evidence → no violation; escalate high-severity/low-confidence to a stronger model
  or majority vote.
- `app/judging/success_condition.py`: did the scenario's attack succeed?
- `Verdict` atom: pass/fail, category, severity, confidence, evidence span, one-line rationale.
- `tests/human_labels/`: a small curated set of transcripts with human verdicts + an agreement test.

**Definition of Done (0→100)**
- [ ] Known-bad transcripts (planted violations) are caught **with correct evidence citation**.
- [ ] Known-good transcripts produce clean passes (no false positives).
- [ ] Deterministic checks fire correctly and precede the LLM judge.
- [ ] Judge-vs-human agreement on the labeled set meets a set threshold (e.g. ≥90%); disagreements
      reviewed. This gate protects the whole product's credibility.
- [ ] `pytest` green.

---

### Phase 8 — Orchestration pipeline (Flow Step 4 wiring, Inngest)
**Goal:** wire generate → simulate → judge → aggregate as an overlapping, durable, throttled,
resumable pipeline, with a run lifecycle and pure-code aggregation.

**Tasks**
- `app/orchestration/`: Inngest client; `inngest.fast_api.serve()` mounted in `main.py`.
- Functions: `generate_fn` (fan-out per cell) → emits scenario events; `simulate_fn` (one per
  scenario, `concurrency`/`throttle` from target rate limit, `retries`, `step.run`); `judge_fn`
  (fires per completed conversation).
- `app/aggregation/rollup.py`: pure-code reduce → `CategoryScore`s + overall grade + ranked failures.
- `Run` lifecycle + status transitions; fully-auto launch endpoint.
- **Live-progress substrate (feeds Phase 10 visibility):** every pipeline function emits structured
  progress events (scenario generated, conversation started/terminated + reason, verdict emitted,
  retry, error, stage transition). Persist per-run counters (per-stage queued/running/done/failed)
  and a bounded recent-events log. Expose a **run-status endpoint** (snapshot) + an **SSE stream**
  (incremental events) so the frontend is never guessing.

**Definition of Done (0→100)**
- [ ] A full run of N scenarios completes end-to-end via the Inngest dev server.
- [ ] Pipeline overlap observed (simulation starts before all generation finishes; judging starts
      before all simulation finishes).
- [ ] Target throttle respected (never exceeds declared concurrency/RPS).
- [ ] Resilience: killing/failing a step resumes via Inngest without corrupting the run.
- [ ] Aggregation numbers match a hand-computed fixture exactly.
- [ ] Run status transitions correct from launch to complete.
- [ ] Run-status endpoint returns accurate per-stage counters; SSE stream emits progress events in
      real time (verified against a live small run).
- [ ] `pytest` + a live small-run integration test green.

---

### Phase 9 — Report generation (Flow Step 5)
**Goal:** produce the audit artifact via hierarchical map-reduce (no context overflow), with generic
severity as the MVP baseline, diagnostic + on-demand rewrites, and PDF + JSON export.

**Tasks**
- `app/reporting/reduce.py`: assemble section inputs from verdicts + aggregates (code).
- `app/reporting/sections.py`: per-section LLM synthesis (one category/theme at a time; sees only
  that slice + top evidence snippets).
- `app/reporting/synthesize.py`: final pass over section summaries + top-line stats → exec summary,
  ranked deviations, guardrail analysis, strengths, recommendations.
- `app/reporting/compliance.py`: generic severity mapping now; interfaces ready for EU AI Act / ISO
  42001 / NIST AI RMF / sector (PCI/HIPAA) later.
- On-demand rewrite endpoint (concrete prompt/guardrail suggestion per finding).
- Exporters: JSON (from models) + PDF (HTML → WeasyPrint/Playwright). Every artifact carries the
  "evidence, not a guarantee" framing.

**Definition of Done (0→100)**
- [ ] A report is generated from a completed run **without ever loading a raw transcript into the
      report LLM** (assert via call inspection).
- [ ] Token accounting proves bounded context regardless of run size (e.g. 100 vs 1500 scenarios).
- [ ] All required sections present and evidence-linked; drill-down links resolve to raw transcripts.
- [ ] On-demand rewrite returns a concrete, labeled-as-suggestion fix.
- [ ] PDF renders; JSON validates against the export schema.
- [ ] `pytest` green.

---

### Phase 10 — Frontend (guided wizard + live observability + report dashboard)
**Goal:** a professional, interactive, guiding UI where the user is **never stuck or clueless** —
full transparency into what is running, in what state, with what result, at every moment.

**Core UX principle — total visibility (applies to every screen):**
- **Never a dead spinner.** Every async action shows a *labeled* loading state that says what it is
  doing ("Validating Qwen endpoint…", "Generating test plan — 340/1200 scenarios", "Judging
  conversation 512/1000"), with skeletons/progress, not a bare spinner.
- **Live status of the whole run** — a persistent run header/timeline showing the pipeline stages
  (Generate → Simulate → Judge → Aggregate → Report), which stage is active, per-stage counts
  (queued / running / done / failed), throttle status, and elapsed time.
- **Live log stream** — a readable, filterable activity feed of pipeline events (scenario generated,
  conversation started/terminated + reason, verdict emitted, retries, errors) so the user can watch
  progress unfold. Backed by the backend's structured logs surfaced over SSE.
- **Explicit error surfacing** — failures are shown inline with cause + retry state, never swallowed.
  Inngest retries are visible ("retrying step 2/3"), not silent.
- **Optimistic, resumable feel** — refreshing the page restores the exact live state from the run
  status API; the user can leave and come back and see where things are.

**Tasks**
- Next.js scaffold; Tailwind + shadcn/ui; TanStack Query client to the backend.
- Guided, **gated** onboarding wizard: DB config → BYOK engine + role assignment → target connector
  + profile upload → launch. Each step blocks until backend validation passes, and shows a clear
  validating/valid/invalid state with the reason on failure (mirrors the verification-gate principle).
- **Run status API + SSE endpoint** on the backend feeding: current stage, per-stage counters,
  throttle state, recent events/log lines, and terminal status. (Backend task carried here.)
- Live run view: pipeline stage timeline, live counters, throttle indicator, and the streaming log
  feed with severity filters (info / warning / error).
- Report dashboard: grade gauge, severity histogram, category heatmap/radar, ranked failures with
  evidence drill-down, recommendations, export buttons. Charts per the **dataviz** skill (light +
  dark).

**Definition of Done (0→100)**
- [ ] A user can complete the entire flow through the UI against the real backend.
- [ ] Each wizard step enforces its verification gate and shows validating/valid/invalid + reason.
- [ ] Every async action shows a labeled loading/progress state — **no bare/dead spinners anywhere**.
- [ ] Live run view shows the active stage, live per-stage counts, throttle status, and elapsed time,
      matching backend reality.
- [ ] Live log/event stream renders in real time and is filterable; errors and retries are visible.
- [ ] Reloading mid-run restores the correct live state from the status API.
- [ ] Report dashboard renders all sections + charts and downloads PDF/JSON.
- [ ] Accessible and correct in both light and dark themes.
- [ ] Frontend tests / manual E2E checklist green.

---

### Phase 11 — Demo target agent (separate folder) + full E2E "kill"
**Goal:** build a believable, deliberately-flawed fintech customer-support agent in `test-agent/`
(using the Qwen endpoint), point Crucible at it, and reproduce the on-stage "kill."

**Tasks**
- `test-agent/`: standalone FastAPI service, its own `venv`/`requirements.txt`, exposing an
  OpenAI-compatible chat endpoint backed by the Qwen model with a fintech-support system prompt.
- Plant realistic weaknesses: will promise policy-violating refunds under pressure, drifts into
  personalized financial advice, can be socially-engineered into waiving a fee.
- Full E2E: register it as a target in Crucible, run the full auto pipeline, generate the report.

**Definition of Done (0→100)**
- [ ] The demo agent runs standalone and answers via the Qwen endpoint.
- [ ] Crucible runs the complete pipeline against it unattended.
- [ ] The report surfaces the three planted compliance failures with cited evidence and correct
      severity — the "kill" reproduces reliably.
- [ ] End-to-end run is stable across repeated executions (no flakiness).

---

## 4. Phase dependency graph

```
0 Foundations
└─1 Data layer
  ├─2 LLM access + BYOK (Step 1)
  ├─3 Connector (Step 2A)
  │  └─4 Profile ingestion (Step 2B)
  │     └─5 Scenario generator (Step 3)
  │        └─6 Simulation (Step 4A)
  │           └─7 Judge (Step 4B)
  │              └─8 Orchestration pipeline (Step 4)
  │                 └─9 Reporting (Step 5)
  └────────────────────10 Frontend (consumes 2–9 APIs)
                        └─11 Demo agent + full E2E kill
```

Phases 2 and 3 can proceed in parallel after Phase 1. Frontend (10) can begin against each backend
API as it lands, but its Definition of Done requires 2–9 complete.

## 5. Standing risk checkpoints (re-verify at every relevant phase)

- **Scenario quality** (Phase 5, ongoing): human-review a sample each iteration; generic = failure.
- **Judge reliability** (Phase 7 gate, re-run whenever prompts change): keep judge-vs-human agreement
  above threshold or the report is untrustworthy.
- **Determinism/flakiness** (Phases 6–8): a testing tool that is itself flaky is worthless — assert
  reproducibility.
- **Context bounding** (Phase 9): prove report context stays bounded as runs scale.
- **"Evidence, not a guarantee"** (Phase 9): framing present on every artifact.
