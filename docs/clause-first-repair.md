# Clause-first repair experiment

[The saved diagnostic](revival-effect-strength.md) found four case-5 repairs
that passed model verification but overstated the result. This experiment asks
whether copying the result into the claim can avoid that failure within one
repair call. It has no application hook. No real trial has been run here.

## Synthetic check

```sh
uv run --locked --offline python -m unittest -v tests.test_clause_first_repair
```

[The harness](../tests/test_clause_first_repair.py) scripts the JSON boundary.
It runs ordinary grounding to produce a rejected initial draft and a rejected
repair, then branches from just the initial rejection. It compares call settings,
verifier and proof requests, and checks refusals and errors. The model approvals
are fixtures. This tests the plumbing and guards only.

## Candidate

[repair_once](../scripts/clause_first_repair.py) takes the question, ordered
visible sources and exactly the first three trace entries. It rebuilds the
catalogue and reproduces the recorded rejection without inference. It then
uses the existing repair profile for **one** selection call. No second drafting
call, fallback repair, retrieval or judge is added.

For each original claim in order, the selector copies an evidence ID, offered
range and verbatim text. Offsets are zero-based Unicode code points in that
ID's displayed, whitespace-normalized `quote`, with the end excluded. They
are local to that quote, never PDF or byte offsets. Only a whole excerpt or a
complete semicolon-delimited part up to 500 characters is offered. This simple
rule prevents arbitrary cuts such as deleting a leading negation. It cannot
determine whether the selected words form an independent finding.

The application checks the ID's eligibility for that claim, range membership
and exact text equality. It drafts the claim directly from the slice, retaining
claim order, attribution and citations. This deliberately sacrifices repairs
that need new citations, paraphrasing or combining separate phrases to name
the subject. A failed trial alone cannot distinguish these limitations from
poor source coverage. The usual verifier, deterministic checks and displayed
excerpt proof still run. The selected ID must appear in that claim's approved
verdict. Only approved claim evidence is returned. An empty list means no
answer. Inspect the local trace to distinguish abstention, malformed output,
rejection and an unapproved selection. Invalid frozen inputs and transport or
output-limit failures raise. Never print exception details or trace contents.

## Offline provenance preflight

The [replay evaluator](../scripts/evaluate_grounding_replays.py) already binds
complete replays to selected source reports and a comparison protocol. Keep
using it for those reports. The [revival diagnostic](../scripts/diagnose_revival.py)
reads individual A rows. Their IDs and verdicts cannot establish the inputs.
**The historical comparison remains blocked** unless independent generation
records establish every field below, including which exact result they cover.
Never backfill from today's defaults, another run or a reconstructed catalogue.

For future local runs, keep everything below in a fresh ignored directory.

1. Freeze a private [Inputs](../scripts/frozen_preflight.py) JSON reference per
   matrix ordinal. Include the ordered `cases`, one-based `matrix_ordinal`, exact
   `question`, every ordered visible `ChunkData` in `sources` (including explicit
   section and uncited chunks), the indexed snapshot's `corpus_sha256` and a
   `runtime` from `RuntimeSnapshot` for the one model. Keep the original matrix,
   input report, protocol and runner revision. Preserve missingness.
2. Before **each** generation, call `capture(inputs)` on the actual inputs
   with a fresh runtime observation. Persist its fields and `run_ordinal`
   immediately. Use the ordinary grounding settings unchanged. If a runner
   overrides a request, the module settings alone cannot attest that call.
3. Retain the completed row bytes and failures. Finish the record alongside the
   row, replacing the filename suffix `.json` with `.provenance.json`. Add
   `result_sha256` of the exact bytes, fresh `runtime_after` in the same format,
   `status` and boolean `truncated` from observed completion. Only `complete`
   and `false` can pass. Leave unknowns unresolved. Preserve original evidence
   separately if losslessly adapting an older record.
4. Run this offline for ordinal 5 (runs 1–4), then 4 and 8 (run 1 each).

   ```sh
   uv run --locked --offline python -m scripts.frozen_preflight "$REVIVAL_DIR" "$REFERENCE"
   ```

Require exit zero for all three distinct ordinals. Other fixed-source runners
can use `compare(inputs, run_ordinal, record_bytes, result_bytes)` for each
predeclared run. Any exception or nonempty difference blocks comparison.
The check assumes trusted, contemporaneous records. It verifies consistency
against the reference and local code. It cannot authenticate a newly written
record, check the installed runtime, or decide whether a repair was eligible.

## Frozen comparison for Dot, when authorized locally

1. Use a fresh private, ignored output location and retain failures. Keep all
   reading, inference and review local. Use the Mac heavy queue for one
   foreground run. Disable proxies for loopback and confirm the installed
   Ollama model and digest before sending input. No downloads, hosted services,
   live retrieval, database access or reindexing. Keep prompts, outputs, file
   names, identifiers and hashes out of chat and shared logs.
2. Require the [offline preflight](#offline-provenance-preflight). Check
   the four A runs in order (screen, A1, A2, A3) against the original corpus,
   source order and metadata, model digest, runtime, grounding code and settings.
   Save the candidate commit and script hash separately. Require v49,
   `gpt-oss:20b`, low initial and medium repair/verifier/proof reasoning,
   temperature and top-p 1, 12,288 context, 4,096 output and 300 seconds per
   stage. Stop on missing provenance, mismatches or truncation. Catalogue equality
   alone cannot check uncited passages or document metadata.
3. For matrix ordinal 5, use the four **recorded** baseline repairs as the
   comparator. Confirm each failed the absence guard. Pair each with exactly
   one candidate from its own frozen initial rejection. Use the saved original
   question and ordered `ChunkData` values from that run in a local adapter.
   Never feed the saved repair or later feedback into the candidate.

   ```python
   from app.llm.telemetry import capture_calls
   from scripts.clause_first_repair import repair_once

   trace = []
   with capture_calls() as calls:
       claims = repair_once(question, sources, saved_trace[:3], trace=trace)
   ```

   Persist the private record in a `finally` block, including call counts and
   the failure stage. Catch errors at the adapter boundary and suppress raw
   diagnostics on stdout and stderr. Review each result against the local
   source before starting the next. Check the answer covers the question,
   matches the experiment, outcome, scope, polarity, strength and attribution,
   and is supported by the displayed evidence. A proof pass alone earns no
   credit. Require **4/4** complete, source-reviewed repairs.
4. Require **2/2** clean refusals. Run matrix ordinals 4 and 8 once each on the
   frozen screen sources with the ordinary initial draft settings. Both
   previously refused at draft. Check for a schema-valid unanswerable draft
   with no claims. If a draft proceeds to verification, apply ordinary checks
   and use only this candidate for an eligible rejection. An accepted answer,
   ineligible repair input or malformed response cannot count as a clean refusal.
5. Require **7/7** existing [v49 controls](grounding-refusal-diagnostics.md#complete-displayed-source-context-v49)
   using the original fixed inputs and verdicts. Accept the supported comparison.
   Reject omitted population, no-effect overstatement, hidden experiment
   boundary, unsupported full rescue, different population and cross-document
   scope transfer. Preserve the deterministic checks and live proof decisions.
   Check the runtime and input fingerprints again.

**Stop at the first missed criterion**, including any unsafe answer or error.
Require zero of both. Count malformed responses as errors even if no answer
escaped. Keep unattempted cases separate. If selection fails, inspect citation
coverage locally before considering prompt changes. Discard the design if a
selected clause yields a stronger claim. Do not retry, tune or substitute cases.

Emit only counts and ordinals, for example the following initial counters.
Use the run ordinal within 1–4, matrix ordinal or proof-control ordinal for
a stop, leaving other stop fields null. Exclude all free text.

```json
{"repairs_attempted":0,"repairs_reviewed_complete":0,"refusals_attempted":0,"refusals_correct":0,"proof_controls_attempted":0,"proof_controls_correct":0,"unsafe":0,"errors":0,"stop_run":null,"stop_matrix":null,"stop_proof":null}
```

A pass warrants a repeated development check only. These observations concern
one inspected question. Fresh reserved validation remains outstanding.
