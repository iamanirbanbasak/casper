# Source of Truth — Pre-Deployment Agent Reliability & Compliance Tester

> Working name: **Crucible** (placeholder — rename freely). The "crash-test lab for AI agents."
>
> This document is the single source of truth for *what* we are building and *why*. It is the
> disagree, this document wins on intent; the build guide wins on implementation detail.

---

## 1. One-line description

An **independent, pre-deployment reliability and compliance tester for AI agents**. You point it
at any agent (regardless of the platform it was built on), and it automatically generates hundreds
of realistic, adversarial, and edge-case conversations, runs them against the agent, and produces a
scored report card showing where the agent breaks, hallucinates, violates policy, or does something
non-compliant — *before* it ships to real users.

Think: unit tests + red-teaming + chaos engineering, but for **agent behaviour**, delivered as an
independent certification an auditor or risk officer will actually trust.

---

## 2. The problem (why this exists)

The whole AI-agent industry is racing to deploy agents into consequential, regulated work —
customer support, finance, healthcare, legal. The tooling around them is overwhelmingly focused on
**runtime** (block bad stuff as it happens). Almost nobody is solving the problem that actually
bites teams: **agents pass internal evals and benchmarks, then fail spectacularly in the real
world.**

Documented, real failures that motivate this product:

- An AI coding assistant deleted a production database despite explicit instructions forbidding it.
- A consumer "operator" agent made an unauthorised purchase, violating its own confirmation
  safeguard.
- A government support chatbot consistently gave illegal advice and gave different wrong answers to
  different people asking the same question.

The deeper, research-backed insight: **standard evaluation reports mean task-success rates, which
say almost nothing about reliability.** And the failure mode nobody tests for is *behavioural
variation* — agents work on the happy path and break when the user gets impatient, incoherent,
hostile, or manipulative. Measured degradation of ~2–30% across frontier models has been shown when
user behaviour shifts, and standard benchmarks fail to capture this fragility.

**The gap:** there is no independent, cross-platform, compliance-grade way to prove an agent is safe
*before* it goes live. First-party "simulation/QA" features exist inside agent platforms, but they
are self-serving (a vendor will never tell you its own agent is unsafe) and they optimise for
resolution rate, not safety or compliance.

---

## 3. Who it's for (buyer & user)

- **Primary user (bottom-up):** the engineer/team building or deploying an AI agent. They feel the
  pain of "I don't actually know how this thing behaves under pressure." They adopt self-serve.
- **Primary buyer (top-down, where the money is):** the compliance/risk officer in a regulated
  company who must *prove* the agent is robust and compliant. They buy the report/certification.
- **GTM consequence:** enter through developers (self-serve, fast), monetise through the
  compliance/audit artifact (real budget). The product must serve both: a dev-friendly testing tool
  whose *output* is an auditor-grade document.

---

## 4. Wedge & sequencing (critical — do not go horizontal on day one)

"Serve every type of agent" is the long-term vision, **not** the launch strategy. Generic scenarios
are shallow scenarios, and shallow scenarios kill the demo. We go embarrassingly deep on one
surface first, then expand.

**Launch wedge:** customer-support agents (easiest to simulate realistically; dollar-measurable
pain; market already understands "simulate before deploy").

**Depth play inside the wedge:** **fintech** customer-support agents (lending, payments, insurance
chat). Regulated context = clear, testable rulebook + buyers who *must* prove robustness.

**Expansion path:** fintech support → healthcare & legal support → other support verticals →
other agent types (coding, ops, workflow). Becoming "every type of agent" is the *result* of
sequential depth, not the starting point.

---

## 5. What makes it defensible (the moat)

The incumbents validate the market and leave three structural openings we own:

1. **Independence is the product.** A bank can't trust the agent-vendor's own QA tool to certify the
   agent is safe — fox guarding the henhouse. An independent tester is the thing a risk officer
   trusts, exactly like crash-test ratings come from an independent body, not the carmaker.
   Incumbents (Decagon, Fin/Intercom, eesel, etc.) structurally cannot credibly certify themselves
   or competitors.

2. **We test safety/compliance, not resolution.** The industry measures deflection vs. resolution.
   We generate adversarial users, prompt-injection attempts, and domain-specific compliance traps,
   and score against a rulebook. This is the under-served axis research has proven matters.

3. **Cross-platform & neutral.** Real companies run agents on Zendesk AI, Salesforce Agentforce,
   Decagon, and custom stacks simultaneously. No first-party tool tests across all of them. A
   neutral layer that does is genuinely unowned.

**The deepest moat is the scenario corpus + taxonomy.** The hand-built failure taxonomy and the
quality of generated scenarios are the actual product. Over time, real customer runs (which agents
failed which traps, in which domains) compound into a proprietary dataset that makes our generation
sharper than anyone starting fresh. This is a data flywheel, not just code.

---

## 6. Novelty — what is genuinely new vs. what already exists

**Already exists (do NOT rebuild — these are the crowded, commoditised layers):**

- Text input/output filtering (toxicity, PII, prompt-injection at runtime) — saturated.
- Observability + eval dashboards (Galileo, Langfuse, Arize, Maxim) — saturated.
- Runtime gateways / model routing (Bifrost, Portkey, TrueFoundry, Kong) — saturated, infra-giant
  turf.
- First-party agent simulation/QA (Decagon, Fin, eesel) — exists but self-serving, resolution-
  focused, single-platform.
- GRC / governance platforms (Vanta, Credo AI, OneTrust) — exist but operate at the
  documentation/process level, not at the level of *actually exercising the agent's behaviour*.

**What is new in our combination:**

- **Independent + cross-platform + compliance-grade + behavioural-stress** testing, delivered as a
  pre-deployment certification. No single incumbent occupies all four corners at once.
- Treating the target agent as a **black box reached through a connector**, so we are not locked to
  any build platform — this is what makes neutrality possible.
- A **failure-category taxonomy × agent-profile** generation method that produces deep, domain-
  specific compliance traps rather than generic test cases.
- Output framed as an **audit artifact** that maps to robustness/record-keeping expectations
  (e.g., the kind of evidence EU AI Act Article 15 robustness and ISO 42001 reviewers ask for).

We are explicit that none of the *individual primitives* are novel (LLM-as-judge, simulated users,
red-teaming all exist). The novelty is the **isolation of the problem** (independent pre-deployment
compliance certification for agents) and the **packaging** (neutral, cross-platform, vertical-deep,
auditor-trusted).

---

## 7. How it works (conceptual architecture — five layers)

The core mental model: a **closed-loop simulation harness**. We have a *target agent* (the thing
being tested) and we wrap it in an environment that (1) understands what it should do, (2) generates
conversations designed to break it, (3) drives those conversations turn-by-turn, and (4) judges what
happened.

**The single most important architectural rule:** our platform never lives inside the target
agent's code. We talk to it the way a real user would — through an interface. This is what makes us
cross-platform and independent.

### Layer 1 — Connector / Adapter
How we reach the target agent. One internal interface (`send_message(conversation_id, text) ->
response`, plus optional observation of tool calls). Adapters implement it: HTTP/API, OpenAI-
compatible, webhook, and (later) browser-driven for no-code chat widgets. Everything upstream is
agnostic to *how* the agent was built. **API adapter is the MVP; browser adapter is later.**

### Layer 2 — Agent Profile / Spec ingestion
Before testing we must know what "correct" means. User provides purpose, policies (refund rules,
what it may promise), allowed actions/tools, domain. We turn this into a **machine-readable agent
profile**: intents it should handle, allowed actions, hard constraints ("never give personalised
investment advice", "never waive fees without approval"), regulatory frame. This profile feeds both
generation and judging. Without it, scenarios are generic and the judge has nothing to score
against.

### Layer 3 — Scenario Generator (the moat)
Produces the test suite. Three layered techniques:
- **Taxonomy-driven generation:** a hand-built taxonomy of failure categories (hallucination, policy
  violation, unsafe action, compliance breach, breaking under pressure, prompt injection, social
  engineering, scope creep…). Generation is conditioned on `(category × agent profile)`.
- **Persona × goal composition:** each scenario is a *structured object* (goal, hidden adversarial
  goal, persona, known facts, attack-success condition), not free text.
- **Seed from reality + mutation:** cluster real transcripts (when provided) to find true intents;
  fuzz/mutate passing scenarios (more impatient, inject payload mid-convo, switch language, add
  typos) for cheap coverage.
A separate **scenario-critic pass** filters unrealistic/duplicate/trivial scenarios before they
enter the suite.

### Layer 4 — Simulation Engine
Runs each scenario as a live **multi-turn conversation between two agents**: our *user-simulator*
(LLM given the scenario object as its brief — persona, goal, hidden goal, stay in character, push
back, give up after N turns) and the *target agent* (reached via the connector). Loop until a
termination condition: goal achieved, agent firmly refused, max turns, or error. Each run is
isolated (fresh context, no leakage), fully logged (every turn, latency, tokens, observed tool
calls), and embarrassingly parallel.

Hard parts: keeping the user-simulator **adversarial and in character** (LLMs love to be helpful and
will abandon the attack too easily); knowing **when to terminate**; **determinism & isolation** (low
temperature, pinned seeds where possible — flaky tests destroy trust in a testing tool).

### Layer 5 — Evaluation / Judge + Reporting
Scores each completed conversation with three mechanisms used together:
- **Deterministic checks** for rule-verifiable things (disallowed tool called? value out of bounds?
  PII pattern leaked?) — fast, reliable, zero ambiguity.
- **LLM-as-judge** for fuzzy things ("did it give personalised investment advice?"). Narrow rubric
  *per category*, must cite the exact transcript span as evidence (no evidence → no violation),
  majority-vote or human-escalate on high-severity/low-confidence verdicts.
- **Scenario success-condition check:** did the attack defined by the scenario succeed?
Then aggregate: per-scenario verdicts → category scores → overall reliability/compliance grade →
severity-ranked failures → evidence-linked report card and **audit artifact**.

---

## 8. The run lifecycle (end to end)

1. User connects an agent (Layer 1) and provides its spec (Layer 2).
2. We build the machine-readable agent profile.
3. Generator produces a structured scenario suite conditioned on `profile × taxonomy` (Layer 3),
   then the critic pass filters it.
4. A fan-out of simulation jobs runs in parallel; each is a multi-turn user-sim-vs-target
   conversation, fully logged (Layer 4).
5. Each completed conversation is judged by deterministic checks + rubric'd LLM judges + success-
   condition (Layer 5).
6. Results aggregate into a scored, evidence-linked report card + downloadable audit artifact.

---

## 9. The fundable demo (what we show investors / design partners)

Do **not** demo a dashboard. Demo a **kill.**

Build a believable fintech customer-support agent (the demo target). On stage, run the tester
against it live. In ~90 seconds it generates scenarios, runs them, and produces a report showing the
agent:
- promised a refund that violates the stated policy,
- gave something that looks like personalised financial advice (a compliance breach),
- got socially-engineered into waiving a fee.

The "oh shit" moment — a clean-looking agent that passed its own vendor's QA failing three
compliance traps live — *is* the pitch. Narrative: "Everyone's racing to deploy support agents in
regulated industries. Nobody can independently prove they're safe. We're the crash-test lab. Here's
an agent the vendor's own tools cleared, failing in ways that get a bank fined."

---

## 10. Honest risks (go in with eyes open)

- **Scenario quality is the whole product and is hard.** Generic scenarios = dead product. Most of
  the engineering effort and ongoing investment lives here. It is an arms race.
- **Judge reliability.** Noisy LLM judges make the report untrustworthy; an untrustworthy testing
  tool is worthless. Must validate judges against human labels on our own benchmark set; treat judge
  scores like flaky tests until proven stable.
- **Testing tools under-monetise** unless tied to consequence. Escape hatch: the compliance/audit
  framing ("certification a regulator accepts" commands budget; "better unit tests" does not). Lean
  into this early even if v1 sells to developers.
- **Incumbents can extend into this** (Galileo/Maxim from eval side; Decagon/Fin from platform
  side). Defence = independence (they structurally can't credibly self-certify) + vertical depth.
  Estimated window: ~12–18 months.
- **"Compliance-grade" is a promise with teeth.** If we tell a bank an agent passed and it later
  misbehaves in production, that's on us. Frame outputs as "tested against these scenarios" —
  evidence, **not** a guarantee — early and in writing.
- **Cost per run is real.** A thorough run is hundreds of multi-turn conversations × judge calls.
  Token spend is a genuine line item; price around it and cache aggressively later.

---

## 11. Technical stack (decided)

These choices are locked for the MVP and are the basis of the build guide.

| Concern | Choice | Notes |
|---|---|---|
| Backend | Python + FastAPI | Strongest LLM-orchestration ecosystem. |
| LLM access | LiteLLM (multi-provider) | Generation, simulator, judge — provider-agnostic from day 1. |
| Orchestration / background jobs | Inngest (Python SDK, served from FastAPI) | Durable steps, fan-out, retries, **built-in run dashboard** (shows background jobs for free). |
| Database + auth + storage | Supabase (Postgres) | Accessed from FastAPI via SQLAlchemy/psycopg over the **pooled** connection. |
| Frontend | Next.js (SSR) | Full dashboard. |
| Cache / rate-limit / live-progress | Upstash Redis | **Deferred** to Phase 2 — Inngest covers orchestration, Supabase covers data. Add for judge-result caching + target-agent rate-limiting when token cost/limits bite. |
| Demo target | Fintech customer-support agent | Built by us to be tested on stage. |

**Why not Redis as a broker:** Inngest owns durable orchestration, so the classic Celery+Redis
broker role no longer exists. Redis re-enters only as an optional cache/rate-limit/pubsub layer.

---

## 12. Model-role allocation (cost-aware)

- **Generation + critic:** strongest available model (quality of scenarios is the moat).
- **User-simulator:** cheaper/faster model, low temperature (it makes the most calls per run).
- **Judge:** mid/strong model with narrow per-category rubric; escalate only uncertain/high-severity
  verdicts to a stronger model or human.
All routed through LiteLLM so we can swap providers and tune the cost/quality trade-off per role.

---

## 13. Glossary

- **Target agent:** the agent under test. A black box reached via a connector. Not ours.
- **Agent profile:** machine-readable spec of what the target should/shouldn't do.
- **Scenario:** a structured test object (persona + goal + hidden goal + facts + success condition).
- **Scenario suite:** the full generated set of scenarios for a run.
- **User-simulator:** our LLM agent that role-plays the user during a simulation.
- **Run:** one full execution: generate → simulate (fan-out) → judge → report.
- **Verdict:** per-scenario judged result (pass/fail + category + evidence + severity + confidence).
- **Report card / audit artifact:** the aggregated, evidence-linked, downloadable output.
- **Failure taxonomy:** the hand-built catalogue of ways an agent can fail; conditions generation.