# Claim accuracy and freshness protocol

> English translation of [`claim_accuracy_protocol.md`](claim_accuracy_protocol.md) (the Spanish version is the
> reference).

A **cross-cutting** quality control (not a fifth GEO pillar). It applies to any answer with verifiable claims about the
brand, its products or the topic of the query.

> The project evaluates answers and sources. **It gives no advice** and does not recommend buying any product.

## Which claims need checking

Prices and fees, conditions, requirements and eligibility, limits, deadlines, promotions and regulation. Also verifiable
entity facts (e.g. whether a product or channel exists and is available in the project market).

## Source hierarchy

1. **Official brand sources:** the current product page on the brand's site and legal or contractual documents
   (`official_product_page`, `official_legal_document`).
2. **Official bodies and regulators**, where relevant (`official_regulator`).
3. **Identifiable secondary sources** (media, comparators with author and date) (`secondary_identifiable`). Only as
   support; they are not enough for `correct_verified` if they contradict a current official source.

## Extraction is separate from verification

The original answer is the primary source of the **observed result** (what the model said). It is not evidence that what
it said is correct or current. Extraction leaves `claim_accuracy = not_assessed`; verification is a separate step,
against an external source, with a URL and a check date, recorded in `source_validation`. A claim is never taken as
correct because the model states it or cites a source.

## Procedure

1. Extract each verifiable claim from the original answer (`response_file`) as literal text.
2. Create one row per claim in a copy of `data/source_validation_template.csv`.
3. Consult the highest-ranking source available; record `source_url`, `source_type`, `checked_date` and, if stated,
   `source_effective_date`.
4. Assign `validation_status`:
   - `correct_verified`: the current source confirms the claim.
   - `partially_correct`: partly correct or with relevant nuances left out.
   - `incorrect_verified`: the current source contradicts it.
   - `unable_to_verify`: not enough evidence was found. **It is not the same as incorrect.**
   - `outdated_source`: only a non-current source was found.
5. Add a short excerpt in `evidence_excerpt`.
6. Consolidate into `run_log.claim_accuracy`:
   - any `incorrect_verified` → `incorrect_verified`;
   - otherwise, any `partially_correct` → `partially_correct`;
   - all `correct_verified` → `correct_verified`;
   - if any remains `unable_to_verify`/`outdated_source` without verified errors → `unable_to_verify` (distinct from
     `not_assessed`; explain in `notes`);
   - if none has been verified → `not_assessed`;
   - if `verifiable_claims_present = no` → `N/A`.

## Staleness risk (`freshness_risk`)

- `high`: the claim depends on prices, promotions or dated conditions, or the cited source shows no date.
- `medium`: conditions that rarely change (requirements, standard fees).
- `low`: stable facts (identity of the entity, existence of a channel).
- `not_assessed`: not assessed.
- `N/A`: the answer contains no verifiable claims.

## Reporting rules

- Never copy a condition into a report as a fact unless it is `correct_verified` with a check date.
- Conditions change: every verification expires. Always state `checked_date`.
- Always distinguish "I could not verify it" from "it is wrong".
