# Free-first stack & operating budget

**Goal:** pay ₹0 in incremental service fees during development and the personal beta, within provider terms and quotas. Free plans are constrained, change over time, and don't guarantee availability. Check the linked official pages again before configuring services. No payment method, upgrade, new paid API call, or paid provisioning without Jai's explicit authorization. If free resources are exhausted, pause/limit usage, lower indexing load or switch to a permitted local alternative—not covert billing or artificial keepalive.

## Stack decisions

| Layer | Default for V2 | Free fallback / rationale |
|---|---|---|
| Frontend | Next.js + TypeScript + Tailwind CSS | OSS; Vercel Hobby for personal, non-commercial app. Keep V1 vanilla JS during migration. |
| Backend | FastAPI, Pydantic, Python, SQLAlchemy or scoped Supabase RPC | OSS, local Docker; lightweight FastAPI functions or a single Render Free web service for beta. Use the existing FastAPI core, not a rewrite. |
| Identity | Supabase Auth (email/password, optional OAuth after owner config) | Local auth via Supabase CLI; avoid custom password/cryptography. |
| Data & vector index | Supabase PostgreSQL + pgvector + GIN full-text search | Local PostgreSQL/pgvector; one database initially, no separate paid vector service. |
| File objects | Private Supabase Storage | Local controlled storage; signed upload/download, strict size cap, no public buckets. |
| Durable jobs | PostgreSQL job table + Python worker | Runs as local CPU worker on demand; bounded cloud job endpoint only when feasible. No always-on hosted worker assumption. |
| Cache / quotas | PostgreSQL counters/fingerprints; TTL in-process where safe | Local Redis or Valkey optional, Upstash free Redis if measured need. Never cache across tenant/model boundaries. |
| Document parser/OCR | Docling and/or PyMuPDF (check licenses for selected distribution), Tesseract local | CPU processing only; lightweight parsers first, heavier dependencies outside serverless request. |
| Code parser/scanner | Python AST, Tree-sitter; Ruff and optional Semgrep OSS | Local, read-only; verify rule licenses and sandbox resource constraints. |
| Embeddings | Gemini embedding adapter for eligible public/non-sensitive demo material | SentenceTransformers CPU small model (e.g. BGE-small or MiniLM, benchmark quality/license); keep model fingerprint+dimension separate, consider multilingual model if needed. |
| LLM answers | Groq GPT-OSS 120B currently verified; model ID configurable | Smaller permitted Groq model or local Ollama/llama.cpp if hardware supports and license acceptable; evidence-only mode when offline/no quota. Gemini generation or other free adapters only if justified and authorized. |
| Reranker | CPU cross-encoder (e.g. BGE-reranker-base / MiniLM, benchmark/license check) | RRF and deterministic boosts if resource constraints; no forced cloud model. |
| RAG orchestration | Explicit typed Python interfaces and simple pipeline | Avoid a heavy framework until needed; LangChain/LlamaIndex integrations optional. |
| Evaluation | pytest/unittest + curated gold dataset, RAGAS optionally | Local deterministic retrieval checks, manual claim/evidence review; judges may use tokens, so run sampled tests within quotas. |
| Telemetry | Python structured logs + DB aggregate counters; OpenTelemetry optional | Local dashboard/logs; optional Langfuse OSS/local or verified hosted free quota, redact raw sources/keys, no additional mandatory service. |
| DevOps | GitHub (existing public repo), Actions, Docker Compose | Standard public CI runners; no real secret-bearing tests on untrusted PRs. |
| Domains | Existing free Vercel subdomain for V1 | V2 preview domain; buy a custom domain only if requested. |

## Hosted beta constraints (checked 2026-12-24)

| Service | Free-tier consideration |
|---|---|
| [Supabase pricing](https://supabase.com/pricing) | Free projects: 500 MB database and 1 GB file storage at time checked; project may pause after inactivity. Two active free projects stated. Confirm an unused slot and use a separate V2 project; never touch unrelated projects. Indexes/embeddings consume database space as well. Export DB and objects separately, restore locally. |
| [Supabase pgvector](https://supabase.com/docs/guides/database/extensions/pgvector) | Embeddings can be stored and queried in PostgreSQL; RLS, scoped query functions and indices are implementation work. |
| [Groq rate limits](https://console.groq.com/docs/rate-limits) | Provider quotas are per organization and model. Free limits can change; inspect the account dashboard before demo/load tests. Keep budgets, small contexts, 429 backoff, retry cap and graceful no-AI mode. |
| [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing) / [terms](https://ai.google.dev/gemini-api/terms) | Gemini text embeddings have a free tier, but unpaid inputs may be used for product improvement and terms prohibit sending sensitive/confidential/personal information in applicable unpaid use. Use public/synthetic non-sensitive data only; local processing for private sources unless a permitted privacy-reviewed route is arranged. BYOK/consent is not a waiver. |
| [Vercel Hobby](https://vercel.com/docs/plans/hobby) / [limits](https://vercel.com/docs/functions/limitations) / [terms](https://vercel.com/legal/terms) | Personal/non-commercial use, finite resources and execution duration; no perpetual worker. Verify request and packaging limits. Direct uploads to private storage, not through function request bodies. Preview deploys must not touch V1. |
| [Render Free](https://render.com/docs/free) | Free web service can sleep; cold wake can take ~1 minute and local disk is ephemeral. No free continuously running worker. Do not rely on the free expiring Postgres service; use Supabase. |
| [Upstash pricing](https://upstash.com/pricing/redis) | Optional free Redis currently advertises 250 MB / 500k commands per month. Check limits and billing policy; adding a payment method may upgrade free resources. Do not add it by default. |
| [GitHub Actions billing](https://docs.github.com/en/actions/concepts/billing-and-usage) | Standard hosted runners in public repositories are free; avoid paid larger runners and artifact overages, keep artifacts small, respect intended CI use. |

## Suggested conservative application caps (configure and adjust after testing)

Start with 3 workspaces per beta user, 10 sources/workspace, 4 MB per initial hosted ZIP (raise only after storage/direct upload and resource tests), 1000 active chunks/workspace, 20 MB raw storage/user, 10 chat requests/day/user, one ingestion job/user at a time, response and total context token budget, at most one correction/retry within a fixed time budget. These are **app-side proposals**, not provider allowances; use lower limits when a real quota or hardware constraint requires it. Set a global per-provider request/token cap based on the actual account. Never silently switch to a billable model/provider. A single user must not exhaust shared server keys; all paid usage remains off.

### Environment split

- Local dev: Docker/Supabase CLI, fixture data, local or mocked model adapters and worker. No GPU assumed. Large OCR, rerank and local generation performance depends on available RAM/CPU; test small models.
- Hosted staging: separate approved V2 project/config, public/synthetic fixtures, Vercel/Render free plans where eligible. Run a worker locally when ingesting heavy documents; if offline jobs wait visibly.
- Hosted beta: deploy only verified scope; if always-on worker, bigger storage/compute or commercial usage is required, document the tradeoff and ask owner before buying anything. No promises of free production SLA or indefinite capacity.
