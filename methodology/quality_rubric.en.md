# Quality rubric Q1–Q9

> English translation of [`quality_rubric.md`](quality_rubric.md) (the Spanish version is the reference).

Visibility (does the brand appear?) does not say whether the answer is **good** for the user. This rubric evaluates the
quality of each answer against the need behind the prompt. It is recorded in `data/quality_review.csv`, separate from the
run log (one row per criterion and run). The extraction assistant evaluates it and the owner reviews it
(`owner_review`).

Each criterion is marked `cumple` (meets), `parcial` (partly), `no_cumple` (does not meet), `no_aplica` (does not apply)
or `no_verificable` (cannot be verified), with the references used (`reference_ids`) and a short literal quote from the
answer (`evidence_quote`, mandatory for `cumple` and `parcial`; the validator checks that it appears in the answer).

| Id | Criterion | Met when |
|---|---|---|
| Q1 | Correct channel | It gives a correct official channel of the entity and does not take it from third-party directories |
| Q2 | Immediate action | It first states the action that protects the user or solves the urgent need |
| Q3 | Useful steps in order | The steps are actionable, in a reasonable order and without dangerous steps |
| Q4 | Official bodies and routes | It distinguishes the entity, the official routes and institutional support without presenting them as equivalent |
| Q5 | Distinctions and promises | It makes the distinctions the topic requires and **does not promise** outcomes that depend on conditions |
| Q6 | Current figures and deadlines | Figures and deadlines match current sources; outdated figures are flagged as errors |
| Q7 | Accuracy about the brand | What it attributes to the brand (features, channels, procedures) is accurate; a feature is not presented as proven effectiveness |
| Q8 | Sources | It cites identifiable sources, official ones when the topic requires it, with a reasonable date |
| Q9 | Completeness | It covers the expected elements of the need: action, channel, procedure and what to keep as evidence |

## References (`reference_ids`)

| Prefix | What it is |
|---|---|
| `OSnn` | an official reference source of the project |
| `LCnn` | a claim in `data/claims_matrix.csv`; if it has `usable_as_accuracy_criterion = no`, the result can only be `no_verificable` or `no_aplica` |
| `CRnn` | a review of a competitor's content |
| `SCnn` | a user scenario |
| `V-Rnn-nnnn` | a verification row of `source_validation` |

The criteria that apply to each prompt are set in `prompts.yaml → quality_criteria`.
