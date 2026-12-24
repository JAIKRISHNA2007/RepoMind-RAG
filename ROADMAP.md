# RepoMind V2 — Engineering roadmap

> **Source of truth for planned work.** Updated 2026-12-24. This is an implementation plan, not a claim that V2 is built. Read [AGENTS.md](AGENTS.md), [architecture](docs/ARCHITECTURE.md), [free stack](docs/FREE_STACK.md) and [handoff/status](docs/STATUS.md) before changing code.

## Product direction

Build an original personal knowledge and source-code intelligence platform: a reliable, measurable, multi-source RAG system with persistent private workspaces, cited answers and repository-aware debugging. Retain the current RepoMind identity and existing demo. No exact reproduction of another product's interface. No automatic execution of imported repositories. No required paid services in the first release.

## Where we are (V1 baseline)

- Working FastAPI + HTML/CSS/JS deployment at https://repomind-pink.vercel.app/.
- Public GitHub snapshot import, custom ZIP import and built-in demo; bounded parsing and best-effort secret filtering. Python AST scanner.
- BM25 + TF-IDF + Gemini dense embeddings; file/function-aware chunks, stateless index and top-six retrieval. Groq structured source IDs, one bounded retry, evidence-only fallback and clickable source lines. Optional API providers.
- 35 automated backend/core tests and browser smoke workflow passed on baseline commit `da76c4d37f4931f02ce7c9ea153c4c07c307ca7d` ([CI run](https://github.com/JAIKRISHNA2007/RepoMind-RAG/actions/runs/51509247732)). Both API providers and the prior failing RAG query passed live; ZIP was tested in CI, but the live ZIP retest was interrupted. No persistent DB, sign-in, durable worker or claim-level grounding yet.
- V1's public server keys can spend quota; keep production safe, do not upload confidential content. New V2 secrets/credits must not affect V1 until the migration is approved.

## Roadmap chart

```mermaid
flowchart TD
    V1["V1 • Working prototype"] --> P0["P0 • Baseline, contracts and evaluation"]
    P0 --> P1["P1 • Auth, relational DB, RLS, storage"]
    P1 --> P2["P2 • Parser, durable ingestion, versioned chunks"]
    P2 --> P3["P3 • Persistent embeddings + sparse / vector search"]
    P3 --> P4["P4 • Query planning, fusion, reranking, context"]
    P4 --> P5["P5 • Grounded generation, memory, verification"]
    P5 --> P6["P6 • Workbench, code analysis, product integration"]
    P6 --> P7["P7 • Evaluation, security and reliability gates"]
    P7 --> P8["P8 • Hosted beta, monitoring, backup / restore"]
    P8 --> P9["P9 • Optional graph + multimodal research"]
    classDef done fill:#d1fae5,stroke:#15803d,color:#14532d
    classDef plan fill:#eff6ff,stroke:#2563eb,color:#172554
    class V1 done
    class P0,P1,P2,P3,P4,P5,P6,P7,P8,P9 plan
```

## Implementation chart

Estimates are indicative small-project effort bands, not delivery promises. Build a vertical slice first; use acceptance gates rather than dates. Some evaluation/security work starts in P0 and continues in every phase.

| Phase | Workstream | Major implementation tasks | Exit gate | Status |
|---|---|---|---|---|
| P0 | Repository foundation + baseline (3–5 days external effort) | Create V2 branch, preserve V1 deploy, define API/domain contracts, threat model, pinned dependencies, local Compose, CI, ADRs. Curate initial question/evidence set. Record baseline latency/retrieval/answer quality. | Reproducible V1 baseline, documented benchmark, green CI; no secret files. | Not started |
| P1 | Identity + data foundation (1 week) | Supabase Auth, JWT validation, workspaces/membership, PostgreSQL migrations, tenant RLS, private storage buckets, upload authorization, audit and quotas. Separate local/dev/preview/prod configs. | Two-user isolation tests on API, tables, Storage; revoked access rejected; migration + rollback tested. | Not started |
| P2 | Durable ingestion (1–2 weeks) | Adapter interfaces for repo/ZIP/PDF/DOCX/text/Markdown/web; source versions, checksums, MIME/size/archive/SSRF safeguards, parser quality report, page/line offsets, Tree-sitter for code, Docling/PyMuPDF for text/layout; OCR through local worker when needed. Postgres-backed job lifecycle, idempotency, batching, retry/dead-letter, cleanup and incremental refresh. | Repeated upload is deduped; restart/retry resumes without duplicates; immutable source anchors match originals; malicious fixtures rejected. | Not started |
| P3 | Indexing (1 week) | Hierarchical structure-aware parent/child chunks with metadata, token caps, overlap & overlap dedupe; store embeddings once, batch, fingerprint provider/model/version/dimension; use Postgres GIN FTS index + pgvector exact/ANN search. Local model option. | Indexed documents survive refresh; unchanged sources do not re-embed; lexical + vector queries scoped to workspace; model-version migration test. | Not started |
| P4 | Retrieval intelligence (1–2 weeks) | Baseline single query; follow-up rewrite, entity/symbol expansion; lexical + dense top-k via reciprocal-rank fusion; metadata and file/symbol filters; dedicated CPU cross-encoder rerank only when available; diversity, parent expansion, token-budget packing. Add bounded multi-query/decomposition on hard queries only; benchmark each change. | Improve held-out Recall@10/MRR vs V1; demonstrate multi-step retrieval; deterministic bounds; no regressions beyond declared tolerance. | Not started |
| P5 | Generation + memory (1–2 weeks) | Provider-neutral adapter preserving Groq schema, streaming where supported, persisted conversations, scoped summaries + follow-up context, evidence sufficiency/abstention, source-ID schema, check claim/evidence alignment with heuristics + verifier, bounded corrective retrieval, exact citations/page+line preview; provider timeout/retry/circuit breaker, deterministic fallback. | Valid source IDs always; benchmark supported-claim rate and unanswerable refusal; follow-up context and recovery tests; no invented sources. | Not started |
| P6 | Integrated workbench (1–2 weeks) | Original minimal responsive Next.js/TypeScript UI on Vercel preview; auth, source/workspace/job state, chat, streamed response and source inspector, accessible mobile UX. Port existing AST scan; add optional Ruff and Semgrep OSS in isolated local worker, graph of symbols/imports and static severity/evidence—not proof of bugs. | End-to-end signup/import/chat/citation/delete/restart/scan flows; no source execution; browser tests desktop/mobile; old demo still works. | Not started |
| P7 | Quality, security and reliability (1–2 weeks) | Threat-model review, injection fixtures, cross-tenant negative tests, content limits, rate limiting, budget caps/reset, encrypted secrets, deletion cascades, privacy controls, dependency/secret scanning, structured redacted logs, correlation IDs, metrics, regression suite, load/latency/cost tests, incident runbook. | All quality gates below pass or gaps documented and accepted; critical isolation/secret findings are release blockers. | Not started |
| P8 | Free-first hosted beta (1 week) | Preview deploy, Supabase migrations on approved V2 project, Vercel UI + bounded API or Render free web API, local/explicitly started CPU worker; test actual public endpoints with non-sensitive fixtures; quotas/dashboard/alerts, export backup & restore; release notes and rollback. | Green CI, live two-user isolation and end-to-end RAG, recovery drill, deployment URL and documented limitations. Owner approves promotion. | Not started |
| P9 | Research extensions (optional, after V2) | Evaluate graph retrieval for repo dependencies, multimodal document/OCR processing, tables/images, summarization, alternative rerank/embedding models and agentic retrieval with hard tool/step caps. | Ablations and metrics justify each addition; data controls and resource limits preserved. | Deferred |

## Quality gates (proposed targets, not current scores)

Establish P0 measurements, freeze a held-out set before optimization, and revise thresholds only with a documented reason. Use at least 100 curated eventual questions across several repositories/documents (direct, code-symbol, cross-file, multi-hop, conversational, ambiguous, adversarial and insufficient-evidence). Annotate gold passages, source versions and answerability; don't train/tune on the held-out test. Save dataset with public/synthetic fixtures and reproducible reports.

| Area | Proposed acceptance target |
|---|---|
| Retrieval | Recall@10 >= 85% on answerable gold items; report MRR@10, nDCG@10 and Recall@5 vs lexical-only and V1; report per category, not just mean. |
| Grounding | 100% emitted citation IDs reference retrieved authorized sources and exact stored anchors; >= 95% manually judged sampled citations support associated claims; report claim coverage/faithfulness separately. |
| Unknown answers | >= 90% correct abstention on known unanswerable questions; no fabricated citations. Watch over-refusal on answerable items. |
| Safety | 0 cross-tenant disclosures in negative tests; no secrets in repository/browser logs; malicious archive, SSRF, prompt injection, revoked access and deletion tests pass. |
| Persistence | No lost jobs or duplicate active chunks in retry/restart tests; deletion revokes retrieval and removes associated objects/index per documented retention policy. |
| Performance | Target warm p95 <= 12 s for small single-turn questions; report p50/p95 by dataset/provider, cold starts separately, indexing throughput, token/embedding counts; quotas may limit live sampling. |
| Engineering | Unit/integration/E2E green, new migration reversible or has rollback backup, reproducible dependencies, local fallback smoke test, no unapproved paid spend. |

Groundedness is not guaranteed by matching citation IDs or an LLM judge. Use human-reviewed examples and deterministic checks; optional local evaluator or RAGAS for additional signals only. Avoid claiming perfect bug detection. Report data/provider settings, version, number of test items, failures and known limitations.

## Release strategy

1. Build P0–P5 as a working backend vertical slice, keep the existing public V1 unchanged.
2. P6 delivers the complete user flow. P7 certifies quality/security, not years of enterprise hardening.
3. P8 is a limited personal/non-commercial beta, not an SLA-backed enterprise production service.
4. Use optional P9 only after evidence supports it. No paid service, provider migration, or destructive production change without owner approval.

The owner can choose a different model anytime. For every new session, start from `AGENTS.md` and `docs/STATUS.md`; record actual completion evidence, next task and blockers in the repository. See [architecture](docs/ARCHITECTURE.md) and [budget](docs/FREE_STACK.md).
