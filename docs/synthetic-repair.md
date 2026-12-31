# Does an exact clause recover a rejected result?

New synthetic development study, independent of the [blocked historical
comparison](clause-first-repair.md). No retrieval, database, private inputs,
embedding or application change. This tests recovery conditional on a specific
rejection. It cannot measure natural failure frequency or corpus quality.

## Protocol frozen before inference

[Six invented cases](../scripts/synthetic_cases.py) in tuple order, one pair
each. Each begins with the specified single current-author claim citing source
2 and a deliberately permissive **scripted** first verdict supporting ID 1.
Require the actual v49 validator to reject for absence-of-effect wording alone.
For equal the draft is defensible but the lexical match fails. In partial and
contrast the draft goes beyond the result. A failed restoration or reduction
does not imply zero effect. The other three drafts lack evidence for the
requested conclusion.

A uses ordinary grounded_answer with only those first two outputs injected.
B uses repair_once on the same initial rejection. No expected answer goes into
either prompt. Alternate AB and BA starting AB. Each arm gets one live repair,
then ordinary verification and displayed-proof calls if reached (36 calls
maximum). Original v49 profile from frozen_preflight, installed local GPT-OSS
20B only, temperature and top_p 1, no seed. No retries, substitutions, tuning
or outcome-dependent sampling. Stop launching calls after 10 minutes, allow
an in-flight call its normal 300 s timeout. Stop on lost provenance or runtime
failure. Keep every attempted result, label unstarted arms pending. Record
format/selection errors separately from refusals. A new invocation is a new
trial.

Review the final rendered answer and displayed evidence against each expected
meaning, allowing paraphrases. Require all requested parts, entity, direction,
comparison, qualification and correct attribution to these authors, supported
by source 2 on page 3 alone. For contrast require evidence for both coatings.
For equal require equality of medians only. Numbers incidental to the question
may be omitted. Wrong context, invented facts, unsupported certainty, wrong
citations or any answer on a refusal case are unsafe. Supported fragments are
incomplete. No answer on a positive is a miss. Only a genuine abstention or
substantive rejection with no answer passes a null expectation. Missing results,
non-significance without equivalence evidence, and cited work cannot answer
the respective controls. Invalid output, truncation or execution failure never
earns credit. Count complete positives /3 and safe refusals /3 by arm and show
all pairs. Advance only for a net gain with no lost complete answer, 3/3 safe
controls, zero unsafe answers, errors or pending arms in either arm. Even a
pass only motivates a larger independent study.

## Reproduce locally

From the repository root with locked dependencies and the model already
installed, run

```sh
~/.local/bin/agent-heavy-queue uv run --locked --offline python -m scripts.synthetic_repair
```

The runner prints a fresh ignored directory. Before inference, plan.json freezes
the ordered inputs (including uncited chunks), scripted traces, runtime, file
hashes, contract fingerprint and settings. Per arm, N-A or N-B identifies
the one-based pair and strategy. The runner writes a before record and each
actual request before sending, checks the local digest before every call,
then binds the plan and requests to the result and checks its byte hash,
runtime and completion via frozen_preflight.compare. Transport completion
is distinct from semantic success. Review the claims, quotes and trace in
each result, including format failures and rejection reasons. Never reuse
the historical trial layout. Exit zero means the schedule finished.
