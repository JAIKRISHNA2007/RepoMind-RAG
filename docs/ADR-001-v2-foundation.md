# ADR-001: V2 Foundation Technical Stack

**Date:** 2026-12-24  
**Status:** Proposed  
**Context:** P0 — Baseline and foundation phase

## Decision

RepoMind V2 will use the following core technical stack for identity, persistence, retrieval, and generation:

### Database & Storage
- **PostgreSQL with pgvector extension** via Supabase
  - Single relational database for all entities (workspaces, sources, chunks, jobs, conversations)
  - pgvector for dense embedding storage and approximate nearest neighbor (ANN) search
  - PostgreSQL GIN indexes for full-text search (lexical retrieval)
  - Row-level security (RLS) policies for tenant isolation
  - Foreign keys and constraints for data integrity

### Authentication & Authorization
- **Supabase Auth** for identity management
  - Email/password authentication (OAuth optional for future)
  - JWT-based session tokens with short expiration
  - Service role credentials for worker processes (bypasses RLS, requires explicit workspace scoping)
  - User-scoped authenticated database connections for API requests

### Object Storage
- **Supabase Storage** for private file objects
  - Workspace-prefixed bucket keys for isolation
  - Signed short-lived upload/download URLs
  - Size limits enforced (4 MB initial upload cap for hosted environment)
  - Private buckets only, no public access

### Job Queue
- **PostgreSQL job table with atomic row locking**
  - `FOR UPDATE SKIP LOCKED` for safe concurrent worker claims
  - Job states: queued → processing (with lease) → indexed/failed/cancelled
  - Idempotency keys to prevent duplicate processing
  - Bounded retry attempts with exponential backoff
  - Checkpoint columns for resumable long-running jobs
  - **Rationale:** Avoids adding Redis/Celery complexity; sufficient for initial scale; proven pattern for durable queues

### Embedding Provider
- **Gemini text embeddings** for public/non-sensitive content
  - Free tier available for development and personal use
  - Terms prohibit sensitive/confidential/personal information in unpaid tier
  - **Fallback:** SentenceTransformers CPU model (e.g., BGE-small, MiniLM) for private sources
  - Store embedding fingerprint (provider/model/dimension/version) with each vector
  - Separate indexes per model family to prevent dimension mismatches

### LLM Provider
- **Groq with structured output** (currently qwen2.5-coder-32b-instruct)
  - Verified working in V1 with strict source citation schema
  - Free tier with rate limits
  - JSON schema enforcement for citation validation
  - **Fallback:** Evidence-only mode (no LLM generation) when quota exhausted or offline
  - Future: Local Ollama/llama.cpp for truly offline operation

### Reranking
- **CPU cross-encoder** (BGE-reranker-base or MiniLM-based)
  - Local execution, no external API dependency
  - Applied to fused candidate list (top ~20 from RRF)
  - Deterministic fallback to reciprocal rank fusion (RRF) + metadata boosts if resources constrained

### Document Parsing
- **Docling and/or PyMuPDF** for PDF/DOCX (license-compliant distribution)
- **Tree-sitter** for code structure (functions, classes)
- **Python AST** for Python-specific analysis
- **Tesseract** for OCR when needed (CPU-local, opt-in)

### Code Analysis
- **Ruff** (linter/formatter) and **Semgrep OSS** (static analysis)
  - Read-only, sandboxed execution
  - Heuristic findings with severity/evidence, not guaranteed bug detection
  - Optional; not required for core RAG functionality

## Rationale

### Why PostgreSQL over separate vector DB?
- Reduces operational complexity (one database to manage)
- pgvector provides sufficient performance for initial scale (thousands of chunks)
- Enables transactional consistency between metadata and vectors
- RLS policies work uniformly across all tables
- Supabase free tier includes PostgreSQL; separate vector DB would add cost/complexity

### Why Supabase over custom auth?
- Avoid building custom password hashing, session management, email verification
- JWT standard, works with PostgreSQL RLS
- Supabase CLI enables local development without cloud dependency
- Free tier sufficient for personal beta (500 MB database, 1 GB storage at time of ADR)

### Why PostgreSQL job queue over Redis/Celery?
- One fewer dependency to deploy and maintain
- Sufficient for initial scale (not building high-throughput queue)
- Durable by default (survives worker restart)
- Can upgrade to dedicated queue later if justified by load

### Why not LangChain/LlamaIndex?
- V1 already has working retrieval and generation pipeline
- Keep explicit typed interfaces for testability and observability
- Can integrate framework later if orchestration complexity justifies it

### Why Gemini + Groq (dual provider)?
- Gemini: Free embeddings for non-sensitive content, good quality
- Groq: Fast inference, structured output support, free tier
- Separation of concerns: embedding vs generation
- Risk mitigation: if one provider unavailable, can fall back to local embedding + evidence-only mode

## Consequences

### Benefits
- Free-first stack aligns with project budget constraints
- Postgres-centric approach reduces moving parts
- Supabase provides local development path (Supabase CLI)
- Clear tenant isolation story with RLS
- Established Python ecosystem libraries

### Limitations
- Supabase free tier has storage limits (500 MB DB, 1 GB files)
- Free projects may pause after inactivity
- Provider quotas constrain throughput (rate limiting required)
- PostgreSQL job queue not ideal for high-volume background processing
- Gemini terms prohibit sensitive data in unpaid tier (requires local fallback for private repos)

### Migration Path
If constraints become blockers:
- Scale up Supabase tier or migrate to self-hosted PostgreSQL
- Add dedicated vector database (Qdrant, Weaviate) if pgvector insufficient
- Migrate to Redis-backed queue if job throughput becomes bottleneck
- Add enterprise LLM provider (OpenAI, Anthropic) if Groq insufficient

## Alternatives Considered

### Separate vector database (Qdrant, Weaviate, Pinecone)
- **Rejected:** Additional service to deploy and maintain; pgvector sufficient for initial scale; would add cost

### Custom authentication (bcrypt + JWT library)
- **Rejected:** Security-critical code; Supabase Auth is battle-tested and free

### Redis + Celery for job queue
- **Rejected:** Additional infrastructure; not needed for initial scale; can add later if justified

### OpenAI API
- **Rejected:** No free tier; Groq provides structured output and free quota

### LangChain for RAG orchestration
- **Rejected:** Adds abstraction layer; V1 already has working pipeline; can integrate later if needed

## References
- [Supabase Pricing](https://supabase.com/pricing) (checked 2026-12-24)
- [pgvector documentation](https://github.com/pgvector/pgvector)
- [Groq rate limits](https://console.groq.com/docs/rate-limits)
- [Gemini API terms](https://ai.google.dev/gemini-api/terms)
- [FREE_STACK.md](FREE_STACK.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
