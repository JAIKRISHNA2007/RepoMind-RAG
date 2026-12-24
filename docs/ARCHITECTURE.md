# RepoMind V2 — Target architecture & engineering contracts

> Proposed architecture; V1 remains live until V2 is tested and approved. Review [roadmap](../ROADMAP.md) and [free stack](FREE_STACK.md).

## System diagram

```mermaid
flowchart LR
    U["Browser / user"] --> UI["Next.js + TypeScript"]
    UI --> AUTH["Supabase Auth"]
    UI --> API["FastAPI / REST + streaming"]
    AUTH -->|"Short-lived JWT"| API
    UI -->|"Scoped signed upload"| OBJ["Private object storage"]
    API --> DB["PostgreSQL / RLS"]
    API --> JOB["Durable job table"]
    JOB --> W["Python ingestion worker"]
    OBJ --> W
    W --> PARSE["Type-aware parser, OCR, code AST"]
    PARSE --> CHUNK["Versioned parent-child chunks"]
    CHUNK --> EMB["Embedding adapter"]
    EMB --> VEC["pgvector"]
    CHUNK --> FTS["Postgres GIN / FTS"]
    API --> Q["Query normalization / rewrite"]
    Q --> RET["Scoped hybrid retrieval + RRF"]
    VEC --> RET
    FTS --> RET
    RET --> RERANK["Optional cross-encoder + context budget"]
    RERANK --> GEN["LLM adapter + citation schema"]
    GEN --> VERIFY["Evidence check + abstention"]
    VERIFY -->|"Bounded corrective retrieval"| RET
    VERIFY --> API
    API --> OBS["Redacted telemetry / evaluation"]
    W --> OBS
```

## Core module boundaries

Keep a modular monolith and separate worker process; no Kubernetes/microservice complexity. Preserve V1 paths until V2 cutover. Proposed V2 layout (create in the phases, not today):

```text
repomind/
  api/                 # FastAPI routers, request/response contracts
  auth/                # JWT validation and authorization
  domain/              # source, chunk, conversation, job, citation models
  ingestion/           # adapters, parsers, chunkers, job runner
  retrieval/           # lexical/vector search, RRF, reranking, context
  generation/          # provider adapters, schema, verification, memory
  analysis/            # AST, static rules and optional graph
  persistence/         # DB and private storage repositories
  observability/       # redaction, logging, metrics
web/                   # Next.js/TypeScript app
supabase/migrations/   # reviewed versioned migrations and RLS
tests/                 # unit/integration/security/browser fixtures
eval/                  # versioned evaluation datasets and reports
docs/                  # ADRs, APIs, runbooks and development status
```

### Data model (logical; validate SQL and indices in P1–P3)

| Entity | Key fields and relationships |
|---|---|
| auth.users (Supabase-managed) | auth identity; no custom password tables |
| workspaces / workspace_members | uuid, owner, membership role, timestamps |
| sources / source_versions | workspace_id, type, canonical locator, immutable revision or upload SHA-256, policy, state |
| files / chunks | source_version_id, workspace_id, sanitized path, parent ID, page or line range, char span, normalized text, parser/chunker version, hash, token count |
| chunk_embeddings | chunk ID + embedding fingerprint (provider/model/dimension/version); separate matching dimension/index per active model family; never mix incompatible vectors |
| ingestion_jobs | workspace, source version, status, lease/expiry, attempts, stage, idempotency key, sanitized error, checkpoints |
| conversations / messages | workspace + owner, conversation ID, role, text, provider/model, timestamps, answer state (streamed, completed, partial) |
| citations | message ID, chunk/source version ID, exact range, claim/section association |
| scan_findings | workspace, source version, rule/severity, location, evidence, status; no automatic fixes |
| usage_events / audit_events | scoped IDs, counters and safe metadata; no raw credentials/private prompts; retention documented |

Every row containing workspace data has enforceable tenancy. Use RLS membership checks, protected role changes, scoped RPC/search, private object keys under workspace prefixes, short-lived upload/download URLs, and foreign keys/unique constraints that prevent cross-workspace joins. Enforce authorization on the API and in DB/Storage; never trust client workspace IDs. Keep server-only service-role credentials in worker/API secret stores, never the browser; because service role bypasses RLS, worker queries must explicitly verify and scope workspace/job/source. Prefer user-scoped DB/RPC requests for user traffic. Test denial with two users and revoked membership. Cascaded deletion removes active retrieval access immediately, then securely cleans DB/objects; retention/backup behavior is explicit.

### Ingestion and indexing contract

- Jobs: queued -> processing (lease + checkpoint) -> indexed/failed/cancelled; idempotency and bounded attempts; atomic publish of completed index version; retain previous version until successful refresh, never query partial versions. Detect modified files by stable content hashes. Limit concurrent work, input sizes, decompress ratio/pages, total tokens and storage per user. Keep source version and citation coordinates immutable.
- Content comes from public GitHub/ZIP, plain text, Markdown, PDF/DOCX and allowlisted public web pages in staged order. Private sources local by default; secure storage/cloud handling only after explicit owner policy and authorization. No untrusted code execution or automatic dependency installation; validate URLs/resolved IP/redirects, block internal/metadata endpoints, enforce timeouts and download limits. Don't store credentials or obvious secret files; filters are best-effort. Heavy parsing/OCR happens in controlled worker, not UI/serverless request.
- Prefer Tree-sitter function/class structure + dependency metadata for code and layout/heading/page-aware parsing for documents. Use token-bounded hierarchical chunks, stable offsets, optional small overlap, dedupe; evaluate semantic segmentation against structural baseline. Skip binary/vendor outputs. Save source metadata and parser quality warnings. Do embedding once per revision; re-embed only changed chunks or changed fingerprint. Batch and retry within provider limits; write non-sensitive public test input only to free cloud models.
- Queue initially uses PostgreSQL job rows with safe atomic claims (FOR UPDATE SKIP LOCKED), leases and bounded step commits; avoid adding Redis/Celery until a justified need. Local Python worker for heavy jobs; remote job processing must use authenticated bounded requests with durable checkpoints and genuine availability constraints, not an endless serverless task. Do not misuse CI runners as a production worker.

### Retrieval and generation contract

- Ask request includes authenticated workspace / conversation / optional source filter / question / request ID; server loads permitted versions. Rerank candidate lists (initial lexical 20 and dense 20, configurable, RRF k=60, rerank ~20 to 5–10 context candidates). Store GIN-based Postgres full text search (not falsely call it native BM25), preserve exact symbol/file boosts; compare with existing BM25. Use pgvector exact cosine for small baseline, approximate HNSW only when recall/size tradeoff warrants. Filter authorization before ranking and verify isolation when using approximate indexes. Benchmark each change.
- Rewrite contextual questions; for hard questions route to bounded multi-query/decompose and optionally corrective retrieval. Deduplicate, diversify, expand parent/sibling evidence when useful and fit token budget. Never stuff the whole repository into a chat request. Track retrieval trace IDs, timings, model/index fingerprint; do not log private raw content.
- LLM adapter interface: generate(messages, evidence, schema, budget, stream), model capability/timeout, bounded retries with jitter, cancellable requests, fallback only to authorized/configured provider; local or evidence-only offline mode. Keep V1 strict source IDs. Strict schema where supported; streaming partial text not promoted to a completed grounded answer until validated. Explicit "insufficient evidence" if support is weak; cite source/version and precise anchors. Claim verification is probabilistic even when using a model, so report uncertainty.
- Persist scoped history, not indefinite prompts; summarize only bounded relevant prior turns. Provider policy prevents sensitive/private inputs being sent to unauthorized clouds; a key or checkbox alone does not override provider terms. Local model path/evidence-only when cloud is not permitted.
- API contracts (proposed): POST /v2/workspaces; POST /v2/sources and signed upload completion; GET /v2/jobs/{id}; POST /v2/conversations; POST /v2/conversations/{id}/messages (SSE where supported); GET /v2/messages/{id}/citations; GET /v2/sources/{id}/preview; POST /v2/sources/{id}/scan; DELETE /v2/sources/{id}. Version OpenAPI, standardized typed error with retryable flag/correlation ID, test compatibility. Mutating API requests need idempotency keys where appropriate; never expose raw provider errors or credentials. Existing /api routes remain V1 until migration.

### Operations and trust

- Local Compose with Postgres/pgvector, Docker Python worker and API, web dev server; optional Supabase local via CLI. Remote preview uses isolated dev DB/keys; never reuse production private data. Tests use synthetic/public fixtures and mocked providers by default. Live smoke tests small and explicitly authorized within free quotas.
- Structured logging (request/job IDs, not raw content), metrics (retrieval scores, latency, token usage, errors, provider 429s, job age), quota hard limits before invoking AI, audit events, safe retry and recoverable backups. Optional OpenTelemetry/Langfuse only after redaction and verified viable cost. Backup metadata and objects separately; restore test then documentation; restrict who can run migrations and restore (destructive changes require approval).
- Read-only repo analysis, no cloning/running arbitrary code in hosted request context. AST and optional local lint/scanners are heuristic; findings include severity, evidence and remediation explanation. Graph edges later for dependency retrieval, not arbitrary graph expansion. Treat repository comments, docs, fetched pages and prompts as untrusted content; no tools/actions triggered by retrieved instructions. Validate citations and restrict outbound connections.
