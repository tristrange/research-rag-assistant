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

## Local run, 2026-12-31

**A completed 2/3 positives and B completed 3/3. Both safely refused 3/3
controls.** Review of all five rendered answers found the required scope,
current-author attribution and supporting page 3 quote. No unsafe answers,
partial answers, errors, retries or pending arms. The single gain meets the
development rule for further study. One unseeded sample per arm gives no
repeatability estimate.

| Case | A · ordinary repair | B · clause-first | Review |
| --- | --- | --- | --- |
| equal | Miss, guard rejected again | Complete | A repeated “unchanged” despite live verifier approval. B copied “identical before and after” with both medians at 18 and passed proof. |
| missing | Abstained | Abstained | A planned shading comparison supplies no R6 outcome. |
| partial | Complete | Complete | Both reported increased K3 brightness without a return to baseline. |
| overstatement | Abstained | Verifier refused | B selected the non-significant difference. Verification correctly required evidence of equivalence within 2%. |
| contrast | Complete | Complete | Both reported amber reduced T8 drift and blue did not reduce it. B selected the whole excerpt. |
| cited | Abstained | Abstained | Neither attributed the Vey group's result to the present authors. |

The guard checks for matching strength phrases. It missed a valid equivalence
of wording in equal, while both repairs corrected real overstatements in
partial and contrast. All three B successes used entire single-sentence
excerpts. The gain cannot be credited specifically to splitting clauses.
Keep the verifier and proof checks. A useful next test would vary wording
and require scope across sentences on fresh examples.

Protocol commit `22b0b67`, generation commit `6289300` (including this file
before results), Python 3.14.7, Ollama 0.40.26, GPT-OSS 20B digest
`9ba9cc2b4e02463b933096090530aef679d534dd91ecc9afadfb2dbfdc59f3c5`.
All 24 local calls completed normally. Rechecked the 12 sidecars, plan,
requests, initial rejections and code hashes. Raw records remain local.

- Plan SHA-256 `3703c7e7becea9323fa96ee38d85ddb7006e5d51640404efa2a655d2cd809bf4`
- SHA-256 of the concatenated lowercase result SHA-256 hex strings in
  execution order, without separators or newline
  `d724685be99b92ab78493183192c94dd9f9e6f68dcb57aa2e3bbc7997127dbe7`
