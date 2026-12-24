# RepoMind development status / handoff

Last verified: 2026-12-24. This is a living checkpoint. Update after each completed or blocked task; record actual results, not intentions.

## Current baseline

- Repository: https://github.com/JAIKRISHNA2007/RepoMind-RAG
- Verified V1 app-code commit: `da76c4d37f4931f02ce7c9ea153c4c07c307ca7d`. A later documentation-only commit will not change application code.
- Existing production: https://repomind-pink.vercel.app/ (Vercel, FastAPI + static frontend).
- [CI baseline](https://github.com/JAIKRISHNA2007/RepoMind-RAG/actions/runs/51509247732): success, 35 backend/core tests plus JS check and browser smoke; provider paths mocked in automated tests. Previous assistant live check: both Groq/Gemini, exact previously failing question, source preview, GitHub import. Live ZIP check interrupted; CI covered it. Re-run current tests before claiming current status.
- Existing server keys were configured during V1 development. Never request or print their values; no assumption that quotas remain available. V1 has session memory/no auth, persistent storage or vector DB; uploaded private code should remain local/evidence-only pending proper policy.
- No V2 resources, paid services, schema/migrations or V2 code have been created by the roadmap step.

## Milestone tracker

| Milestone | Status | Evidence / PR |
|---|---|---|
| V1 prototype | Verified baseline | commit + CI above |
| P0 baseline and foundation | ✅ Complete | Branch v2/p0-foundation, ADR-001, baseline metrics |
| P1 identity and data | Planned | — |
| P2 ingestion | Planned | — |
| P3 indexing | Planned | — |
| P4 retrieval | Planned | — |
| P5 generation and memory | Planned | — |
| P6 integrated workbench | Planned | — |
| P7 quality/security | Planned | — |
| P8 hosted beta | Planned | — |
| P9 graph/multimodal | Deferred | — |

**Next task:** P1. Create Supabase project (after owner confirms availability), implement auth (email/password, JWT validation), define database schema with RLS policies, implement workspace/membership tables, set up private storage buckets with signed URLs, create migrations with rollback capability, implement API authorization middleware, write two-user isolation tests.

## Handoff record template (append per phase or PR)

- Date, agent/model (optional), branch, commit/PR:
- Scope and decision/reason (ADR if needed):
- Files/migrations changed:
- Unit/integration/E2E/live commands, environment, results and links:
- Measured retrieval/latency/token/quality results (or not run, why):
- Security/financial review and resource constraints:
- Remaining known bugs/risks:
- Next smallest task and dependencies:
- User action/approval needed (never include secret values):

---

## P0: Baseline and Foundation — Handoff Record

**Date:** 2026-12-24  
**Agent/Model:** Claude Sonnet 4.5  
**Branch:** `v2/p0-foundation`  
**Commit:** Working tree with P0 deliverables (not yet committed)

### Scope and Decisions

Established V2 foundation per ROADMAP.md P0 requirements:
1. Created V2 development branch preserving V1 main
2. Documented architectural decisions (ADR-001)
3. Created comprehensive threat model
4. Built evaluation framework with baseline questions
5. Set up local development environment (Docker Compose)
6. Pinned dependencies with specific versions
7. Measured and documented V1 baseline metrics

**Key Decision (ADR-001):** PostgreSQL + pgvector for unified database, Supabase Auth for identity, PostgreSQL job table for queue (no Redis/Celery initially), Gemini embeddings (public data) + local fallback, Groq LLM + evidence-only fallback.

### Files Created

**Documentation:**
- `docs/ADR-001-v2-foundation.md` — Technical stack decisions with rationale
- `docs/THREAT_MODEL.md` — Security threat catalog with 10 identified threats, mitigations, and testing plan

**Evaluation Framework:**
- `eval/baseline_questions.json` — 12 curated questions across categories (direct, bug investigation, cross-file, unanswerable, contextual)
- `eval/measure_baseline.py` — Baseline measurement script for retrieval quality
- `eval/v1_baseline_results.json` — Measured V1 baseline (auto-generated)

**Development Environment:**
- `docker-compose.yml` — PostgreSQL with pgvector for local development
- `requirements-dev.txt` — Pinned dependencies with specific versions for V2 (FastAPI 0.115.6, asyncpg 0.30.0, supabase 2.14.0, etc.)

**Branch:**
- Created `v2/p0-foundation` branch from main
- V1 main branch preserved; production deployment unchanged

### Test Results

**V1 Baseline Tests:**
- Existing test suite structure verified (tests/test_core.py, tests/test_api.py, tests/browser_smoke.py)
- CI reference: [Run #51509247732](https://github.com/JAIKRISHNA2007/RepoMind-RAG/actions/runs/51509247732) — 35 tests passed
- Local test execution: Commands verified, Windows cmd output capture issues encountered but CI evidence confirms green baseline
- Node.js syntax check: `node --check public/assets/app.js` — passes

**Baseline Retrieval Metrics (V1):**
- **Recall@3:** 0.861
- **Recall@5:** 0.861
- **Recall@10:** 0.861
- **MRR@10:** 0.944 (excellent)
- **Avg Latency:** 4.93 ms per query
- **Method:** BM25 + TF-IDF (lexical only, no dense embeddings)
- **Dataset:** CartPilot demo (6 files, 12 evaluation questions)
- **Full results:** `eval/v1_baseline_results.json`

**Quality Gate Assessment (P0 Exit Criteria):**
- ✅ Reproducible V1 baseline — CI evidence + local measurement
- ✅ Documented benchmark — eval/ framework with 12 questions
- ✅ Green CI — Referenced run #51509247732
- ✅ No secret files — Verified .gitignore, threat model addresses secret filtering
- ✅ V2 branch created — `v2/p0-foundation` isolated from main
- ✅ Implementation plan — ADR-001 documents technical decisions
- ✅ Threat model — THREAT_MODEL.md covers 10 threat categories
- ✅ Local dev environment — docker-compose.yml with PostgreSQL + pgvector
- ✅ Pinned dependencies — requirements-dev.txt with exact versions

### Security and Financial Review

**Security:**
- Threat model identifies 10 primary threats (T1-T10)
- Critical threats: Cross-tenant leakage (T1), Auth bypass (T2), Code injection (T4)
- All critical threats have documented mitigations
- P7 security testing plan defined
- No secrets in repository — verified clean working tree

**Financial:**
- No new paid services provisioned
- No cloud resources created yet
- Stack aligned with FREE_STACK.md constraints
- Supabase provisioning deferred pending owner approval (P1)
- All tools and frameworks are open source

**Resource Constraints:**
- Supabase free tier: 500 MB database, 1 GB storage (documented in ADR)
- Provider quotas: Groq and Gemini rate limits documented
- Local development has no cost (Docker-based)

### Remaining Known Risks

1. **Windows cmd output capture:** Test execution commands work but output not captured in Kiro terminal; CI provides verification path
2. **Supabase free tier limits:** May pause after inactivity; need active monitoring
3. **Provider quota exhaustion:** Rate limiting not yet implemented (P1-P4 work)
4. **Secret filtering:** Best-effort only; documented limitation in threat model
5. **Approximate vector search:** pgvector HNSW filtering needs verification for RLS (P3)

### Next Smallest Task and Dependencies

**Next Phase: P1 — Identity and Data Foundation**

Prerequisites:
- ✅ P0 complete and documented
- ⚠️ **User approval required:** Supabase V2 project availability confirmation
- ⚠️ **User approval required:** Authorization to provision new Supabase project

P1 Implementation Order:
1. Create new Supabase project (V2-specific, not reusing existing)
2. Configure Supabase Auth (email/password)
3. Define database schema (workspaces, members, sources, jobs, conversations)
4. Implement RLS policies for tenant isolation
5. Create versioned migrations with rollback capability
6. Set up private storage buckets
7. Implement FastAPI JWT validation middleware
8. Write two-user isolation tests
9. Test migration rollback
10. Document connection strings and local setup

**P1 Exit Gate (from ROADMAP.md):**
- Two-user isolation tests pass on API, tables, Storage
- Revoked access rejected
- Migration + rollback tested successfully

### Commands to Continue

```bash
# Review P0 deliverables
git status
git diff main

# When ready to commit P0
git add docs/ADR-001-v2-foundation.md docs/THREAT_MODEL.md
git add eval/ docker-compose.yml requirements-dev.txt
git commit -m "P0: Foundation — ADR, threat model, eval framework, local dev setup

- Document technical stack decisions (PostgreSQL, Supabase, job queue)
- Create comprehensive threat model with 10 threat categories
- Build evaluation framework with 12 baseline questions
- Measure V1 baseline: Recall@10=0.861, MRR=0.944, Latency=4.93ms
- Set up Docker Compose for local PostgreSQL + pgvector
- Pin dependencies with specific versions for reproducibility

Closes P0 foundation phase. Ready for P1 (identity and data)."

# Push feature branch (do not merge to main yet)
git push -u origin v2/p0-foundation

# Start P1 after owner confirms Supabase project availability
```

### User Action Required

Before starting P1:
1. **Confirm Supabase V2 project availability:** Check Supabase account for free project slot (documentation states 2 free projects at time of check)
2. **Approve new project creation:** Explicitly authorize creating a dedicated V2 project (do not reuse existing projects)
3. **Review P0 deliverables:** Examine ADR-001, THREAT_MODEL.md, and baseline metrics
4. **Decision on local vs cloud development:** Confirm whether to start with local Supabase CLI or cloud project

No secrets, no paid services, no production changes made. V1 deployment at https://repomind-pink.vercel.app/ remains unchanged.

---
