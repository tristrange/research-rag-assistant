# Why one answer never reached proof

**29 December 2026 · Saved development cases · Analysis at `84d861a`**

Case 5 stopped at the same point in all four baseline runs. Every repair asserted
absence of an effect without the explicit wording required in its evidence.
The model verifier approved each repair. The deterministic check stopped each
one before proof. Keep that check. The next experiment should test how the
repair constructs the claim.

## What stopped the baseline

The four A runs used the same six answerable cases and two controls. Recorded
input, corpus and settings metadata matched across runs. A used `gpt-oss:20b`,
low draft and medium verifier reasoning, temperature and top-p 1, 12,288 context
tokens and 4,096 output tokens. These are repeated observations on six inspected
questions. They do not measure performance on new questions.

| Matrix ordinal | Screen | A1 | A2 | A3 |
| --- | --- | --- | --- | --- |
| 1 | Pass | Pass | Attribution flag | Pass |
| 2 | Pass after repair | Pass after repair | Identifier | Verifier schema |
| 3 | Draft refusal | Draft refusal | Pass | Draft refusal |
| 5 | No-effect claim | No-effect claim | No-effect claim | No-effect claim |
| 6 | Pass | Pass | Pass | Pass |
| 7 | Pass after repair | Pass after repair | Verifier output limit | Pass after repair |
| Complete in saved audit | 4/6 | 4/6 | 2/6 | 3/6 |

Controls 4 and 8 refused at draft in every run. Of 24 answerable trials,
14 reached proof and all 14 passed it. The saved audit counted 13 complete.
A2's attribution flag and output exhaustion were separate cases. The former
passed proof. The latter stopped at 4,096 tokens. A3's schema failure was an
overlong claim-verdict reason. Audit labels have not been independently reviewed.

## Why prioritize case 5

1. **The strength error recurred after repair.** Across eight attempts, all eight
   verifier outputs approved coverage, support, relevance and attribution.
   Seven failed the absence-of-effect guard, including all four repairs. In
   the remaining attempt the selected evidence lacked a required identifier.
   Each repair changed the claim text. Three repeated the same strength error
   and one introduced it.
2. **Choosing different IDs alone cannot fix those seven attempts.** Reapplying
   [the same check](../app/grounding_validation.py) to every eligible excerpt
   for each claim still failed seven times out of seven. Eligibility is limited
   to the draft's cited sources. This lexical test cannot establish what the
   full paper says, whether another source would help, or whether the guard
   missed a valid paraphrase. No deterministic defect was demonstrated.
3. **Other losses were less repeatable.** Case 3 refused before verification
   three times. Case 2 failed after repair for two different reasons. Final proof
   rejected zero baseline candidates. Even recovering case 5 alone would leave
   A2 and A3 below the [5/6 target](status.md).

The other saved arms already provide a contrast. B and C each scored 3/6.
On case 5, B failed proof twice. C and Q produced claims that did not trigger
the strength rule and passed proof. Their evidence choices also differed.
Q scored 6/6 once, but its repeat lacks final proof. L had five length errors.
The 8,192-token H audit counted 1/6 complete and flagged one unsafe answer. These observations
cannot isolate a model, sampling or composition effect.

## Reproduce the stage counts offline

From this checkout, point the command at the local revival directory containing
`matrix.json` and the four A runs. No model, source PDF or database is needed.

```sh
uv run --locked --offline python -m scripts.diagnose_revival "$REVIVAL_DIR"
```

The [reader](../scripts/diagnose_revival.py) handles this experiment's per-case
JSON layout. It prints only run labels and outcome arrays in matrix order,
initial attempt first. The ordinary [replay diagnostics](grounding-refusal-diagnostics.md#verification-diagnostics)
group several guards under `verifier_rejection`. Here the reader matches the
recorded rejection to the actual guard before checking the eligible catalogue.
`absence_no_match` means neither the selected excerpts nor the full eligible set passed the guard. `absence_unselected_match`
means another eligible excerpt satisfied the lexical rule, which alone cannot
establish support. The [synthetic test](../tests/test_diagnose_revival.py)
demonstrates that even a different outcome can supply matching words.

The table also uses the retained audit summaries and structured per-answer
flags. The reader does not rescore answers. Keep all inputs local and ignored.

## One next experiment, then stop

Freeze the four case-5 initial rejections. Compare the recorded repairs to one
local candidate per rejection using the same model, sources, budgets and one
repair. Change only how the repair obtains its result wording. Have it select
an exact result clause from its cited evidence before composing the claim.
Keep the existing verifier, attribution, identifier, strength and proof checks.
Do not grant support merely because a clause matches.

Require four complete, source-reviewed repairs out of four, both refusal
controls and all seven proof controls correct, and zero unsafe answers or
errors. Preserve failures and stop at the first missed criterion. If a valid
clause cannot be selected, inspect citation coverage locally before changing
any prompts. If a valid clause is selected but the claim strengthens it,
discard this repair design. A pass justifies a repeated development check,
with fresh reserved validation still outstanding.
