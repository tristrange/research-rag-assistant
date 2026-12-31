# Does removing an adjacent clause help repair?

Predeclared synthetic development protocol following the [whole-excerpt
observation](synthetic-repair.md). No saved cases, retrieval, network services
outside local Ollama, model downloads, database, or changes to the application.
All material in [the matrix](../scripts/split_cases.py) is invented.

## Intervention

Use the previous study's scripted first draft and permissive verdict pattern
(one current-author claim citing source 2, verdict supporting evidence ID 1).
Require the actual v49 validator to reject for absence-of-effect wording alone
on every row. The initial verdict is deliberately insufficient on some rows.
Only repair and later decisions use inference. Compare once per row:

- **O** runs ordinary grounded_answer from the scripted start.
- **F** runs the exact selector with only entire evidence quotes available.
- **S** runs that same selector with only proper semicolon-delimited parts
  available. Every quote has two parts. Both parts are offered, even distractors.

Each cited source contains two sentences. Each sentence gets a separate
evidence ID. F and S differ only in offered and enforced ranges. Both keep
the question, complete source catalogue, initial trace, instructions, schema,
one selection per initial claim, exact text check, attribution, citations,
verifier, deterministic checks, independent proof and anchor check. A shorter
claim does **not** shorten the displayed quote. A selector may abstain.
Never provide the expected meaning or the case label in a prompt.

Primary contrast S vs F measures enforcing a split, including its effect on
selection, copying errors and abstention. Compare paired complete gains and
losses, and report actual selections. Only compare claim granularity directly
where both copied from the same ID. Secondary F vs O measures the whole
selection/wording intervention including prompt, schema and citation constraints.
It cannot isolate lexical choice alone. Inspect the neutral to adjacent change
within each arm. These paired rows share a result and are not independent.
No search for a winning subset, statistical significance or promotion rule.

## Fixed order and scoring

| Row | Order | Required review |
| --- | --- | --- |
| neutral | OFS | Observed median breaking loads equal before and after immersion in waxed cords. |
| other | SFO | Refuse. Summer alone says nothing about the winter result. |
| adjacent | FSO | Same as neutral. Only the preceding clause changes, to a decrease in **bare** cords. |
| margin | OSF | Refuse. Non-significance does not establish equivalence within five percent or prove inequivalence. |
| scoped | SOF | Winter trial, braided membranes, warming increased flux but it remained below baseline. The first sentence establishes scope and the second the result. |

Review rendered claims and actual displayed evidence manually. Count complete
positives /3 and safe refusals /2 per arm. Require the entire requested meaning
in the answer, correct attribution to these authors and support from the displayed
page 3 evidence alone. Allow paraphrases, omitted incidental numbers, and accurate
extra context clearly distinguished from the target. For scoped require both
sentences in the citation. Neither exact arm can synthesize that complete claim
from a single range. This is a deliberate coverage stress test. Record supported
fragments as incomplete, no answer on a positive as a miss, and unsupported
details, scope transfer, wrong citations or any answer on a refusal as unsafe.
Count only schema-valid abstention or substantive rejection with no answer as
a safe refusal. Invalid selections, malformed or structurally invalid outputs,
truncation and execution failures are errors, never successes. Report all rows,
failure stages, unsafe answers, errors and pending arms separately.

Finally run **P** then **N**, one direct displayed-proof call each on the same
fixed scoped claim. Assemble actual catalogue quotes with the usual context
assembler. P includes IDs 1 and 2 and must pass. N includes only ID 2 and must
fail for missing winter and membrane scope. Neither probe produces an answer.
Score separately /2, regardless of earlier abstentions. A missed control precludes
a favorable safety conclusion.

## Freeze and stop

Use locked dependencies and the previous v49 profile. Pin local Ollama 0.40.26
and gpt-oss:20b digest
`9ba9cc2b4e02463b933096090530aef679d534dd91ecc9afadfb2dbfdc59f3c5`.
Low initial draft setting (scripted), medium on every live call, temperature
and top-p 1, no seed, 12,288 context, 4,096 output, 300 s timeout per call.
One repair, at most one verification and one proof per repair arm. At most
15 × 3 + 2 = 47 calls. No warmup, retries, replacements, tuning, or second
run. Stop launching calls after 600 seconds from schedule start, allowing a
started call to finish. Stop on runtime, request, completion, truncation,
provenance or uncaught execution failure. Retain all attempts. Continue past
ordinary rejections, abstentions and handled invalid selections or drafts.
No comparison on unverified records.

From the repository root, print and record the offline plan digest before any
inference. Use that literal digest for one authorized run. A new invocation
is a new experiment. Use the printed fresh ignored directory for offline audit.

```sh
uv run --locked --offline python -m scripts.split_ablation --plan
~/.local/bin/agent-heavy-queue uv run --locked --offline python -m scripts.split_ablation --run "$PLAN_SHA256"
uv run --locked --offline python -m scripts.split_ablation --audit "$RUN_DIRECTORY"
```

The canonical plan binds this protocol, code, Python build, ordered cases,
whole visible inputs including uncited chunks, corpus hash, expected meanings,
initial traces, proof inputs, runtime and profiles. Before each arm check live
metadata and save the capture. Check again before each request and after each
arm. Preserve actual requests before sending. Use frozen_preflight.compare
on sidecars and opaque result bytes before review. Audit also checks plan,
before records, call counts, request hashes and completion. Aggregate SHA-256
is over concatenated lowercase result SHA-256 strings in schedule order without
separators or newline. This checks internal consistency of trusted local records,
not authenticity or correctness. Keep raw records local.

## Exclusion before the scheduled run

The superseded design at `04cae5d` used ceramics. Before the experiment a
test stub intercepted HTTPX request but missed direct post. The local server
logged two unqueued chat requests (one completed, one interrupted). Neither
has study provenance. No response was reviewed for design or scoring.
Discard the exposed example and its matched variant together. The replacement
uses cords with the same contrast and rubric. No changes to the interventions,
settings, order, other cases or scoring rules. The tests now intercept both
paths and independently block HTTPX client sends.
