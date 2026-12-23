# Architectural reassessment handoff

**Prepared:** 2026-12-23 by Mistral 5 Flash (maintenance pass)
**For:** Astra 6.3 (architectural reassessment)
**Repository state:** `d3bbbd3` on `main`

This document is a factual handoff for an independent architectural reassessment.
It distinguishes observations (verifiable against the code) from hypotheses and
recommendations. It does not resolve architectural questions; it identifies them.

---

## 1. What this project is

A local-first, single-user RAG assistant for querying academic PDFs. A FastAPI
application serves a browser UI directly (no frontend build step). PDFs are
indexed into PostgreSQL/pgvector with local Ollama embeddings. Questions are
answered by a local LLM with a claim-level evidence verification pipeline that
can refuse when evidence is insufficient.

**Maturity:** Experimental local portfolio prototype. The original v1
answer-quality target (5 of 6 answerable cases supported on fresh reserved
questions) remains unmet. The best recorded result is 2 of 6.

## 2. Current architecture

### 2.1 Ingestion (`app/ingestion/`)

- **PDF extraction:** PyMuPDF (`app/ingestion/pdf.py`). Text-based PDFs only; no
  OCR. Limits: 500 pages, 100K chars/page, 2M chars total, 10K chunks.
- **Chunking:** Sentence-aware, 500-char target with 100-char overlap
  (`app/ingestion/chunking.py`). Preserves document, page, chunk index, and
  recognized section metadata.
- **Embedding:** Ollama `nomic-embed-text` (768 dimensions), batched at 16 texts
  per call (`app/embeddings.py`).
- **Storage:** PostgreSQL + pgvector via SQLAlchemy (`app/db/models.py`). Two
  tables: `chunks` (text, metadata, vector) and `document_indexes` (provenance:
  PDF checksum, extraction/chunking/embedding versions).
- **Atomic replacement:** Extraction and embedding complete before a transaction
  replaces rows for the exact filename. Failures preserve the previous index.
  A PostgreSQL advisory lock prevents concurrent index modification during
  retrieval (`app/db/index_contract.py`).
- **Identity:** Documents are identified by filename. Distinct papers need
  distinct filenames. No content-based deduplication.

### 2.2 Retrieval (`app/retrieval/`)

- **Vector search:** pgvector cosine distance (`app/retrieval/search.py`).
- **Reranking:** Local `BAAI/bge-reranker-base` cross-encoder via
  sentence-transformers (`app/retrieval/rerank.py`). Downloads from HuggingFace
  on first use.
- **Verified targeted search:** 20 vector candidates → 5 reranked + 1
  page-reserve candidate (highest vector-ranked passage from a document/page
  absent from the 5). Six sources total.
- **Search scopes:** One paper, across-paper top matches, each-paper targeted,
  each-paper overview (tries conclusion → abstract → discussion → results
  sections).
- **Question embedding:** One embedding per request, reused across searches
  within that request. Discarded after the request.

### 2.3 Generation and verification (`app/grounding*.py`)

This is the most complex and most iterated-upon part of the system. The
grounding contract is versioned (`claim-grounding-v49` currently).

- **Draft:** Ollama `gpt-oss:20b` produces a structured draft with claims,
  attribution (`this_document_authors` / `external_publication` /
  `non_study_context`), and source ID citations. Draft reasoning: low.
- **Verify:** A separate model call checks each claim against selected excerpts
  for support, attribution, and whole-question coverage. Verifier reasoning:
  medium.
- **Proof:** An isolated full-question proof check on the final assembled
  evidence context.
- **Repair:** At most one repair attempt after rejection.
- **Deterministic guards:** Named entity/identifier checks, duration consistency
  checks, effect-strength lexical guards. These run before and alongside model
  verification.
- **Refusal:** When checks fail, returns a standard `INSUFFICIENT_EVIDENCE`
  string rather than a partial answer.

The grounding module was refactored into a facade pattern:
`app/grounding.py` (orchestrator) → `grounding_models.py` (Pydantic contracts) →
`grounding_evidence.py` (evidence selection) → `grounding_prompts.py` (prompt
construction) → `grounding_validation.py` (structural/semantic checks). Dependency
direction is one-way; no import cycles.

### 2.4 Application (`app/main.py`, `app/rag.py`)

- **API:** `GET /` (UI), `GET /docs` (API docs), `GET /documents` (library list),
  `GET /status` (service checks), `POST /query` (verified answering only).
- **Concurrency:** One process-local lock rejects overlapping queries (HTTP 429).
  Not shared across workers.
- **Security:** Loopback-only enforcement (client IP + Host header). No
  authentication. Unauthenticated single-user design.
- **UI:** Vanilla HTML/CSS/JS in `app/ui/`. No build step. Light/Dark/Auto theme.

### 2.5 Evaluation (`app/evaluation.py`, `app/answer_evaluation.py`, `scripts/`)

- Retrieval evaluation: Hit@k at page level (`scripts/compare_reranking.py`).
- Answer evaluation: Model-judged (Qwen3 8B) with reference answers
  (`scripts/evaluate_answers.py`).
- Grounding contract tests: Synthetic fixture-based characterization tests with
  SHA-256 pinned prompts (`tests/test_grounding_contracts.py`).
- Live adversarial controls: `scripts/check_grounding.py`,
  `scripts/check_prompt_injection.py`.
- Performance instrumentation: `app/performance.py`, `scripts/benchmark_pipeline.py`.
  Baseline explicitly pending — never measured.

## 3. Key architectural decisions and rationale

| Decision | Rationale | Source |
| --- | --- | --- |
| Local-first, Ollama-only inference | Privacy: PDF content never leaves the machine | `README.md`, `docs/local-usage.md` |
| Claim-level evidence with exact quotes | Academic papers are dense; fluent answers are hard to check. Evidence must be inspectable | `README.md`, `docs/architecture.md` |
| Explicit refusal over hallucination | Better to refuse than fill gaps with plausible-sounding text | `docs/architecture.md` |
| Filename-based document identity | Simplicity for single-user local use | `app/ingestion/indexing.py` |
| Atomic index replacement | Failed indexing must not corrupt the existing library | `app/ingestion/indexing.py` |
| Versioned grounding contract | Prompt/schema changes are semantic changes requiring evidence | `app/grounding_models.py`, `docs/architecture.md` |
| Separate draft and verifier model calls | Independent verification reduces self-confirmation bias | `docs/architecture.md` |
| Page-reserve retrieval slot | Preserves a second selection signal for cohort/timing details | `app/retrieval/rerank.py`, `docs/architecture.md` |
| No frontend build step | Reduces complexity for a local single-user tool | `docs/architecture.md` |

## 4. Implemented capabilities and maturity

| Capability | Status | Notes |
| --- | --- | --- |
| PDF ingestion (text-based) | Implemented, stable | No OCR; scanned PDFs out of scope |
| Vector storage and search | Implemented, stable | pgvector cosine distance |
| Cross-encoder reranking | Implemented, stable | Local BGE model |
| Claim drafting | Implemented, iterating | Quality remains the open problem |
| Claim verification | Implemented, iterating | v49 is the 49th contract revision |
| Evidence display with page links | Implemented, stable | Browser UI shows accepted vs retrieved passages |
| Refusal on insufficient evidence | Implemented, stable | Core safety mechanism |
| Each-paper and overview modes | Implemented, stable | Sequential per-paper processing |
| Library management CLI | Implemented, stable | List, provenance, remove |
| Service health checks | Implemented, stable | Advisory only; no inference |
| Retrieval evaluation | Implemented, limited | Small development sets, page-level labels |
| Answer quality evaluation | Implemented, limited | Model-judged; judge calibration is itself uncertain |
| Performance benchmarking | Instrumented, not measured | Baseline explicitly pending |
| Human quality review | Not done | Optional worksheet outstanding |
| Fresh reserved validation | Not done on current code | Last reserved check was v40 (2026-10-12) |

## 5. Known weaknesses and technical debt

### 5.1 Answer completeness (the central open problem)

The verified pipeline refuses too often on answerable questions. Best recorded
result: 2 of 6 answerable cases supported (target: 5 of 6). The known failure
mechanisms, as documented in `docs/status.md`:

- False per-animal quantifier rejection
- Premature draft refusal
- Repeated no-effect overstatement (drafts overstate; guards must catch)
- Omitted duration evidence

These are documented as hypotheses in `docs/status.md` — each mechanism has not
been individually isolated and confirmed.

### 5.2 Verifier reliability

The LLM-based verifier both rejects sufficient evidence (false negatives) and
can accept unsupported claims (false positives). Deterministic guards mitigate
but cannot eliminate this. The v49 contract added intervening-context proof
windows and lexical strength guards; whether these net-improve reliability is
not established by fresh validation.

### 5.3 Pre-existing test failure (cause unresolved)

`tests/test_grounding_contracts.py` case `malformed_verifier_json` fails on the
local machine due to a SHA-256 digest mismatch on the repair-draft prompt. The
test fails identically at every commit back to the digest-recording commit
(`739538a`), so this is not a regression introduced by recent changes. The
repair prompt includes dynamically generated rejection feedback containing
`str(error)` from Pydantic validation; the specific bytes that differ between
the recorded and locally computed digests have not been identified. The cause
is unresolved pending identification of the differing generated bytes and their
origin. Resolution options (both need owner approval):

1. Re-record digests on the supported target (weakens the contract pin's
   cross-environment value).
2. Identify and eliminate the source of variation in the generated bytes.

### 5.4 Evaluation maturity gaps

- No independent human review has been completed.
- No fresh reserved validation on current code (v49 or later).
- Benchmark sets are small, assistant-authored, and have been used repeatedly
  for tuning (development data, not held-out).
- The model judge (Qwen3 8B) is itself unreliable; judge calibration is
  documented as limited.
- No performance baseline has ever been measured.

### 5.5 Accrued complexity in the grounding pipeline

The grounding contract has reached v49 through incremental fixes. Each fix
added guards, checks, or prompt instructions. The pipeline now includes: draft →
validate → verify → validate → evidence assembly → proof → render, plus
deterministic identifier/duration/strength guards and a single repair loop. This
accrued complexity may itself be contributing to the completeness problem — more
guards means more refusal paths. This is a hypothesis, not an established fact.

## 6. Unfinished or abandoned work

- **v1 answer-quality target:** Unmet. 2/6 vs 5/6 target on answerable cases.
- **Fresh reserved validation:** Not performed on v49 or current code.
- **Human quality review:** Optional worksheet never completed.
- **Performance baseline:** Instrumented but never measured.
- **Branch protection:** Documented as needing owner configuration in GitHub
  settings; not verifiable from the repository.
- **OCR support:** Explicitly out of scope for local v1.
- **Advanced cross-paper synthesis:** Not implemented; across-paper retrieval
  may omit papers.
- **Public deployment:** Deferred; no authentication exists.

## 7. Dependency and tooling concerns

### 7.1 Current stack

Python 3.14, FastAPI 0.162, SQLAlchemy 2.1, pgvector, PyMuPDF 2.1,
sentence-transformers 6.2, Ollama (nomic-embed-text, gpt-oss:20b, qwen3:8b),
PostgreSQL 17 + pgvector (Docker), uv, Ruff, mypy (strict), Playwright, Node.js.

### 7.2 Concerns

- **PyMuPDF 2.x major upgrade:** Changed extraction provenance. Any future
  evaluation must use a freshly indexed corpus; comparisons with pre-2.0 results
  are confounded.
- **sentence-transformers 6.2:** Added onnxruntime, protobuf, flatbuffers, and
  psutil as transitive dependencies. Increases install footprint.
- **FastAPI 0.162:** Recent major version; no known issues but less battle-tested
  than earlier versions.
- **Python 3.14:** Very new; some ecosystem packages may not yet fully support it.
- **No dependency vulnerabilities known:** Dependabot alerts #2–#5 were fixed in
  PR #96 (2026-10-29). No open alerts recorded since.

### 7.3 Routine vs architectural

Routine: keeping dependencies patched via Dependabot (already automated).
Architectural: the PyMuPDF 2.x extraction changes, the sentence-transformers
dependency footprint growth, and whether the Ollama-only inference constraint
should be revisited.

## 8. Evaluation maturity and gaps

| Aspect | State |
| --- | --- |
| Retrieval metrics | Hit@k at page level; small development set |
| Answer quality metrics | Model-judged (Qwen3 8B); judge calibration limited |
| Grounding contract tests | Synthetic fixtures with pinned prompt digests; strong regression protection |
| Adversarial controls | Live synthetic probes for verifier rejection and prompt injection |
| Fresh reserved validation | Not performed on current code |
| Human review | Not performed |
| Performance baseline | Not measured |
| Benchmark corpus | 3 papers with documented provenance and licensing |

## 9. Outstanding architectural questions

These are questions the reassessment should consider. They are not answered here.

1. **Is the claim-level verification approach fundamentally sound, or has
   accrued complexity (v49 of incremental guards) made the pipeline too
   fragile?** The completeness problem (2/6 vs 5/6) might be caused by the
   verification approach itself rather than fixable by further incremental
   guards.

2. **Should the draft and verify steps use the same model?** Currently both use
   `gpt-oss:20b`. Using the same model for generation and verification may
   introduce correlated errors. This was presumably considered early on; the
   rationale is not documented.

3. **Is the filename-based document identity sufficient?** It works for a
   single-user local tool but prevents content-based deduplication and complicates
   corpus management as the library grows.

4. **Should the evaluation strategy be redesigned?** The current approach
   (small assistant-authored development sets + model judge) cannot establish
   general accuracy. A reassessment should consider what evidence would actually
   be convincing.

5. **Is the Ollama-only constraint still correct?** It serves privacy but limits
   model choice to what Ollama supports. The tradeoff is documented but its
   continued validity should be confirmed.

6. **Should the grounding contract versioning continue?** v49 suggests the
   contract is still evolving rapidly. At some point the approach may need
   consolidation rather than continuation.

7. **What to do about the unresolved test failure?** The digest pin is
   valuable but currently fails on the supported local target. This needs
   resolution before the test suite can be fully trusted.

## 10. Constraints

- **Local-first:** PDF content must not be sent to external services without
  explicit user approval. This is a hard privacy constraint.
- **Single-user:** No authentication; loopback-only. Public deployment is out of
  scope.
- **Apple Silicon macOS:** The supported local target. CI runs on macos-15.
- **No paid APIs:** Development has used only local models.
- **Portfolio context:** The project is a portfolio prototype, not a production
  system. The stopping point is documented as acceptable.

## 11. Recommended areas for deeper investigation

1. **Root-cause the completeness problem.** Pick one refusal mechanism (e.g.,
   false per-animal quantifier rejection) and trace it end-to-end through the
   v49 pipeline. The status doc lists four candidate mechanisms; none has been
   individually confirmed.

2. **Audit the v49 guard stack for redundancy.** With 49 contract revisions,
   some guards may overlap or conflict. A systematic review of which guards
   actually fire (and how often) would inform whether consolidation is possible.

3. **Resolve the unresolved test failure.** Identifying which generated bytes
   differ between the recorded and locally computed digests, and why, would
   either fix the test or reveal something important about the prompt
   construction.

4. **Evaluate whether the same-model draft+verify design contributes to
   correlated failures.** This would require experimental comparison, not just
   code reading.

5. **Review the evaluation strategy.** What would convincing evidence of
   answer quality look like for this project? The current approach cannot
   provide it.

## 12. Assumptions inherited from earlier development

These assumptions are embedded in the codebase and documentation. They may
deserve reconsideration:

- **"More guards = better quality."** The v1→v49 progression added guards
  incrementally. The completeness problem worsened or persisted despite (or
  because of) this. The assumption that each additional guard nets-improves
  quality is untested.
- **"The LLM verifier can be made reliable enough."** After 49 revisions, the
  verifier still both over-rejects and over-accepts. Whether this is fundamentally
  achievable with LLM-based verification is an open question.
- **"Filename identity is sufficient."** True for a personal library of a few
  papers; may not scale.
- **"Local-only is the right constraint."** Correct for privacy; may limit the
  project's ambition.
- **"The current roadmap is correct."** The status doc explicitly states the
  previous roadmap may not be the correct one. The reassessment should not assume
  the v1 target (5/6 on fresh reserved questions) is the right goal.

---

## Appendix: Key file references

| Topic | File |
| --- | --- |
| Project status authority | `docs/status.md` |
| Architecture detail | `docs/architecture.md` |
| Configuration reference | `docs/configuration.md` |
| Grounding contract | `app/grounding_models.py` (version), `app/grounding.py` (orchestrator) |
| Ingestion pipeline | `app/ingestion/indexing.py` |
| Retrieval pipeline | `app/rag.py`, `app/retrieval/` |
| API surface | `app/main.py` |
| Configuration | `app/config.py` |
| Database schema | `app/db/models.py` |
| Grounding contract tests | `tests/test_grounding_contracts.py` |
| Evaluation tooling | `app/evaluation.py`, `app/answer_evaluation.py`, `scripts/` |
| Benchmark corpus | `docs/benchmark-corpus.md`, `benchmarks/` |
| Development workflow | `docs/development.md` |
| Agent instructions | `AGENTS.md` |
