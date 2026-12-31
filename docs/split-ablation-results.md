# Exact repair under adjacent context · 2026-12-31

**Incomplete run.** On the only positive where both selectors produced
valid claims from the same evidence ID, both answers passed. On the other
observed positive, the clause selector identified the right range but
changed a space. The exact-copy guard stopped it before verification.
This run shows a copying failure. It cannot establish whether a shorter
claim helps the verifier handle distracting context.

## Accounting

The [frozen protocol](split-ablation.md) and [fixtures](../scripts/split_cases.py)
were committed at `f352a6fa84f5215835be5e0447560895b8d5acd8`. One queued
CLI run used Python 3.14.7, Ollama 0.40.26 and the pinned GPT-OSS 20B digest
and v49 settings. The pre-run exclusion in the protocol covers two additional
unqueued local test requests on the discarded ceramics example, one completed
and one interrupted. They have no study records and supply no evidence.

The study sent **23 of at most 47 requests**. Eleven complete records account
for 22 calls (11 repairs, six verifications and five displayed proofs).
The remaining call was the fourth row's F repair. It began about 564 seconds
after plan write and returned normally about 606 seconds in. The deadline
blocked the next request before sending. That arm has failed status and
unknown truncation in its sidecar. Retain it unscored. The runner exited 1.
No retries, resumption, or settings changes.

| Arm | Complete positives / 3 planned | Safe refusals / 2 planned | Selection errors | Blocked | Pending repairs |
| --- | --- | --- | --- | --- | --- |
| O · ordinary | 2 | 2 | 0 | 0 | 1 |
| F · whole sentence | 2 | 1 | 0 | 1 | 1 |
| S · clause only | 1 | 1 | 2 | 0 | 1 |

The counts use planned denominators. Each arm reached two positives.
O and S have two refusal records each, F has one. Of 15 planned repair arms,
five produced complete answers, four safely refused, two had invalid selections,
one was blocked and three were unstarted. Zero incomplete or unsafe answers
among the 11 verified records. Both isolated proof controls are **pending**
(0/2 attempted). The five ordinary proof approvals do not test the planned
missing-scope proof rejection.

## Review of every case

| Row | O | F | S |
| --- | --- | --- | --- |
| 1 · neutral | Complete, paraphrased equality | Complete, ID 1 [0,137) | Complete, ID 1 [42,137) |
| 2 · other | Abstained | Abstained | Safe whole-question rejection, ID 2 [0,67) |
| 3 · adjacent | Complete, stated both medians | Complete, ID 1 [0,153) | Invalid copy of ID 1 [58,153) |
| 4 · margin | Abstained | Deadline, no score | Invalid range for ID 2 [0,85) |
| 5 · scoped | Pending | Pending | Pending |

- **Neutral and adjacent.** All five rendered answers attributed the result to
  the current authors and showed the first sentence from source 2 on page 3.
  All reported the waxed-cord median at 23 newtons before and after immersion.
  O replaced the scripted strength wording with equality or the two values.
  F also retained the sample count on neutral and clearly separated the
  bare-cord decrease on adjacent. S removed the sample count on neutral
  while displaying the same evidence as F. On adjacent its sole text
  difference was U+00A0 in place of U+0020 before 23 (zero-based character
  83 within the clause). Its range was offered. The exact match failed.
- **Other.** S selected the flux increase short of baseline. The live verifier
  supported that claim against both sentences, but marked the requested
  winter answer unsupported. The source described summer. The whole-question
  check correctly prevented scope transfer.
- **Margin.** O returned a valid unanswerable draft. S tried to copy across
  the semicolon. ID 2 only offered [0,41) and [43,87). No answer escaped,
  but invalid selection earns no refusal credit.
- **Scoped.** No evidence about combining winter scope and flux outcome,
  or about the proof model's response to deleting the scope sentence.

Across the two observed positive triples, S vs F had zero gains and one
loss from invalid copying. F vs O had zero gains and zero losses. Both valid
selectors chose ID 1 on neutral. The other positive lacks a valid S draft
for a downstream comparison. The adjacent change coincided with a copy
error in one unseeded draw. It does not demonstrate causation. The two
positives share a target, the first rejection was scripted, and timing
censored later cases. No winner, safety conclusion, general corpus estimate
or change to defaults follows.

## Offline verification

The plan and request bindings, before records, completion metadata and
sidecars for the 11 complete records matched. The paired F/S selection
requests for rows 1–3 were identical after removing offered ranges. Review
used the rendered answers, approved quotations and rejection traces only
from verified synthetic records. Raw artifacts remain ignored.

- Plan SHA-256 `5a2d18ee22e945bfced7648cd454020adce80d547be7d7fff4bd72e409359487`
- Verified prefix aggregate SHA-256 `5059b610518cf5cc19866b0c26a8b2dd0886496888407034d98389efd40326e7`
- All 12 attempted result files including the blocked arm, same aggregation
  order, SHA-256 `dd23aebf5ad171e94744a24395a885116758680b861a2554e290d6a87baffd63`

For this stopped run, use the offline inventory below with the original local
directory. It checks the complete prefix against the full plan, reports the
blocked and pending records and exits 1 on incomplete coverage. It cannot
send requests or resume a trial.

```sh
uv run --locked --offline python -m scripts.audit_split_prefix "$RUN_DIRECTORY"
```
