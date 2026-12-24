# RepoMind
**AI codebase intelligence & debugging assistant**

A repository-aware retrieval-augmented chatbot designed for a hands-on RAG demo. Import a public GitHub repository, upload a ZIP of source code, or start with an original, intentionally buggy demo repository. Ask architectural questions, diagnose errors, navigate exact source references, and inspect Python static-analysis findings.

## V2 development roadmap

RepoMind is evolving from the working V1 prototype into a full-stack, free-first RAG platform. These are **planning documents**, not completed V2 features:

- [Roadmap and milestone chart](ROADMAP.md)
- [Target system architecture](docs/ARCHITECTURE.md)
- [Free-first stack and service constraints](docs/FREE_STACK.md)
- [Live project status and model handoff](docs/STATUS.md)
- [Contributor / AI agent instructions](AGENTS.md)

The current V1 application remains unchanged. Start with P0; preserve V1 while developing V2 on a focused branch.

## Quick start

Requirements: Python 3.11 or newer, a browser, and optionally Groq and Gemini API keys.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. The sample loads automatically. No key is needed for retrieval, source inspection, ZIP upload or static scanning.

For full conversational RAG, open **Model settings**, enable Groq, enter your own API key and a model ID available in your Groq account, and apply settings. Optional Gemini enables dense semantic retrieval. Keys live only in browser page memory and are sent to the RepoMind API over the current connection; they are never stored in localStorage or in the repository. Alternatively configure keys as process environment variables in a trusted instance. The app never enables providers automatically. Uploading a ZIP switches both providers off until you explicitly enable them again. Never paste a key into GitHub, a public chat, or a committed file.

```powershell
# Optional: configure in a trusted PowerShell process for local use.
$env:GROQ_API_KEY = "your-key"
$env:GROQ_MODEL = "openai/gpt-oss-120b"
# Optional
$env:GEMINI_API_KEY = "your-key"
python -m uvicorn main:app --port 8000
```

The model ID is configurable because provider availability can change. Use a provider key and model available on your account; no paid service is required by RepoMind, but provider usage limits/pricing apply.

## Architecture

```text
GitHub public URL / ZIP / original demo
  -> bounded text ingestion (no clone, install or execution)
  -> Python function/class-aware chunks + overlapping line windows
  -> BM25 + sparse TF-IDF cosine + symbol/filename boosts
  -> optional Gemini dense-vector cosine reranking
  -> top 6 source chunks with exact original paths & line ranges
  -> Groq LLM with evidence-only system prompt + chat history
  -> cited response, structured citation-ID validation and one bounded retry, evidence inspector

Independent Python AST scanner
  -> 10 deterministic rule checks
  -> prioritized findings + file/line/evidence + remediation suggestion
  -> inspect source or ask a contextual debugging question
```

The small repository index is held in the browser page and sent to the stateless API for each request. This supports a serverless deployment without a persistent vector database. Lexical retrieval is always available; a genuine dense embedding provider is optional and currently limited to 100 chunks to bound cost and latency. Evidence-only mode gives ranked source excerpts and matching static signals; it is **not** a generative RAG answer. Groq generates answers only when explicitly enabled and configured. The generator requests structured JSON answer sections with validated source IDs (strict JSON Schema for GPT-OSS), rejects missing or nonexistent IDs, retries transient/invalid/truncated responses once, and reports a safe specific failure reason if evidence-only fallback is necessary. Unknown or insufficient evidence is surfaced instead of inventing a response.

## Demo sequence

1. Open the app and load CartPilot.
2. Ask **How does checkout work?** Inspect the citations.
3. Ask **Why could average_price crash for empty items?** Open the pricing source.
4. Ask **How could we fix it?** to demonstrate conversation context.
5. Select **Bug scan**. Inspect a mutable default argument, potential empty-collection division, swallowed exception, missing HTTP timeout, and dynamic execution pattern.
6. Load a small public repository or upload a ZIP from your own repository. Run a fresh scan.

The original demo is embedded as text only and is intentionally buggy. It is never executed by RepoMind.

## API

| Method | Route | Purpose |
|---|---|---|
| GET | /api/health | Health and provider configuration |
| GET | /api/demo | Original demo source bundle |
| POST | /api/repository | Read a public GitHub default-branch snapshot by resolved commit SHA |
| POST | /api/upload | Raw ZIP bytes |
| POST | /api/scan | Static findings from supplied source files |
| POST | /api/chat | Retrieve and optionally generate a grounded answer from source and history |

Interactive API documentation: /docs (external Swagger assets may be restricted by the strict CSP; use the requests below or /openapi.json).

## Tests

```bash
python -m unittest discover -s tests -v
node --check public/assets/app.js
# Optional browser tests:
python -m pip install playwright
python -m playwright install chromium
# Run uvicorn on port 8765 in another terminal
python tests/browser_smoke.py
```

The automated suite covers six retrieval benchmark queries, source line integrity, all ten static rules, ZIP ingestion and unsafe path/file filtering, chat and follow-up behavior, provider fallback and mocked success, citation validation, mocked GitHub download by immutable commit, semantic fallback, request limits and security headers. GitHub Actions is configured for API/core checks and a real browser smoke test.

### Verification status at handoff

- Latest verified V1: 35 core/API tests and browser smoke passed in [GitHub Actions](https://github.com/JAIKRISHNA2007/RepoMind-RAG/actions/runs/51509247732).
- JavaScript syntax check: passed.
- Actual local HTTP smoke checks: assets, demo, health, debug question: passed.
- GitHub import: mocked HTTP flow passed; verified live on the Vercel deployment with octocat/Spoon-Knife (3 files, fixed commit).
- Groq and Gemini: mocked branches passed; both providers were also verified in the live V1 application, including the formerly failing retrieval question after structured citation output.
- Hosted browser smoke test: passed (demo indexing, debug retrieval, clickable exact line citations, contextual follow-up, five static findings, rerun scan, live GitHub import). Full scripted E2E including ZIP import passed in CI; the final live ZIP retest was interrupted.

## Deployment

The production demo is hosted at https://repomind-pink.vercel.app/. The API and browser workflow were verified after correcting Vercel's static asset routing. A Dockerfile and Render blueprint are also included. Deploy as a Docker web service, select the free tier if available, and configure optional keys in the hosting dashboard. A Vercel FastAPI config is included for serverless deployment; test the resulting deployment, including static files, before relying on it. No external service credentials or paid plans are provisioned automatically.

**Prefer keyless public demos with visitor-supplied keys or restrict a hosted key-enabled instance to trusted users.** A public server key can consume your account's quota. Use only code you are authorized to share with enabled providers. For production, add authentication, quotas, stronger secret detection, durable vector storage, broader language analyzers, observability and dependency scanning.

## Scope and safety

- Up to 120 supported source files, 60 KB per file, 500 KB text, 4 MB custom ZIP (8 MB GitHub archive download); large files and generated/vendor/dependency folders are skipped. Platforms may impose lower request limits.
- GitHub URL ingestion supports public repositories and the default branch; private repositories can be reviewed locally via authorized ZIP.
- There is no code execution, shell invocation, automatic dependency installation or automatic fix application. ZIPs are read in memory, never extracted. Symlinks, directory traversal, some obvious secret files and key patterns are excluded. Secret filtering is best-effort, not a complete data-loss prevention solution.
- Python AST rules are intentionally heuristic. A flagged pattern may be safe in context; a clean scan does not prove correctness.
- Citation ID validation prevents nonexistent excerpt identifiers, not hallucinated interpretation within a cited answer. Review actual code and run tests.
- Conversation history is session-only; refreshing the page clears it.
