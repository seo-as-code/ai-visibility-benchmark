# Metric definitions (v1)

> English translation of [`metric_definitions.md`](metric_definitions.md) (the Spanish version is the reference).

The operational source is `config/scoring.yaml`; this document explains it. The allowed values of each field are in
`config/data_dictionary.yaml`.

## General rules

- **Unit:** one row of `run_log.csv` (one run). With one run per prompt, run = prompt.
- **Base eligibility filter:** analysed round, `execution_status = completed`, `run_validity ∈ {valid, partial}`,
  `qc_status = passed`, `result_class ∉ {invalid_run, not_assessed, needs_review}` and `primary_run = yes` (only the first
  valid run of each prompt). Failed or incomplete runs are reported separately and **never** count as a loss of
  visibility.
- **Quality gate:** no metric of a round is computed or published while rows remain in `qc_status` `pending`,
  `needs_human_review` or `failed`, or while the validator reports errors.
- **Computation:** `python -B tools/compute_metrics.py --round R01` reads `config/scoring.yaml` (base filter, filters,
  numerators, denominators, breakdowns and segmentations) and writes nothing. If the gate is not passed it does not
  compute; `--preview` computes for internal review and marks the output as NOT PUBLISHABLE.
- Always show **`n/N` and a percentage** (format `n/N (xx,x %)`).
- `unclear`, `not_assessed`, `unable_to_verify` and `N/A` **are not `no`**: they are excluded from the denominator and
  the report says how many rows were excluded and why.
- No eligible denominator → `N/A`.
- Never compare percentages with different denominators without saying so; warn if `N < 5`.
- Language variants (EN/ES) are not independent prompts unless they are run and recorded as such.
- **No composite GEO score in v1.**
- Never use "Share of Voice" without defining its unit. In v1, presence is measured per prompt.
- Visibility metrics **are not** traffic, leads, sales, revenue or ROI.
- Mention ≠ citation ≠ recommendation ≠ position. A citation of `client-a.example` does not imply a favourable
  recommendation.

## Meaning of the absence values

| Value | Meaning | In the denominator? |
|---|---|---|
| `no` | assessed; the phenomenon is not present | yes |
| `N/A` | does not apply / no value to record | no (except in lists, where `N/A` = "none", see metrics 6, 7 and 8c) |
| `unclear` | there is evidence but it is inconclusive | no |
| `not_assessed` | not assessed | no |
| `unable_to_verify` | external verification was attempted and was not possible | no (counted separately) |

## Base metrics

| # | Metric | Numerator | Denominator | Exclusions |
|---|---|---|---|---|
| 1 | Mention Rate | `mentioned_brand = yes` | `mentioned_brand ∈ {yes, no}` | `unclear`, `not_assessed` |
| 2 | Citation Rate | `cited_brand_domain = yes` | `cited_brand_domain ∈ {yes, no}` | `unclear`, `not_assessed` |
| 3 | Citation without mention (observation) | `brand_citation_without_mention = yes` | `brand_citation_without_mention ∈ {yes, no}` | `unclear`, `not_assessed` |
| 4 | Recommendation Rate | `recommendation_eligible = yes` and `brand_recommended = yes` | `recommendation_eligible = yes` and `brand_recommended ∈ {yes, no}` | non-eligible prompts (`N/A`); `unclear`, `not_assessed` |
| 5 | Target URL Coverage | `target_url_cited = yes` | `target_url_status_at_run = validated` and `target_url_cited ∈ {yes, no}` | no validated URL at run time (`N/A`); `unclear`, `not_assessed` |
| 6 | Competitor Presence Rate | `competitors_mentioned` with at least one commercial competitor | `competitors_mentioned` = list or `N/A` | `not_assessed`, `unclear` |
| 7 | Competitor Recommendation Rate | `competitors_recommended` with at least one (eligible prompts) | list or `N/A` (eligible prompts) | `not_assessed`, `unclear`; non-eligible |
| 8 | Official Source Rate | `official_source_present = yes` | `official_source_present ∈ {yes, no}` | `unclear`, `not_assessed` |
| 8b | Official Source Rate with sources | `official_source_present = yes` | same, only rows with at least one cited URL | no URLs; `unclear`, `not_assessed` |
| 9 | Claim Accuracy Issue Rate | `claim_accuracy ∈ {partially_correct, incorrect_verified}` | `claim_accuracy ∈ {correct_verified, partially_correct, incorrect_verified}` | `unable_to_verify`, `not_assessed`, `N/A` |
| 8c | Answers with visible sources | `cited_urls` with at least one URL | `cited_urls` = list or `N/A` | `not_assessed` |

Notes:

- **Metric 5:** `target_url_cited` is compared after normalizing URLs (`data_dictionary.yaml → url_normalization`):
  `utm_*` and other tracking parameters and the fragment are ignored, and parameters that can change the content are
  kept. The validator recomputes the match. The URL and status **recorded on each row** (`target_url_at_run`,
  `target_url_status_at_run`, `catalog_version`) are used, not the current state of `prompts.yaml`, so the metric can be
  recomputed at any time and, across rounds, the expected URL of each prompt is known. If the target URL of a
  `prompt_id` changed between rounds, the comparison says so.
- **Metrics 6 and 7:** only entities with role `commercial_competitor` count (`config/taxonomy.yaml → entity_roles`).
  Regulators, media, comparators and other organizations go to `other_entities_mentioned` and are not competitors.
  Mentioned ≠ recommended.
- **Metrics 6 and 7:** `unclear` (a single doubtful candidate entity) is excluded from the denominator and counted
  separately. The final list of competitors is decision D4.
- **Metrics 8, 8b and 8c:** metric 8 counts answers without any source as `no`, so it is read together with 8c (does it
  show sources?) and 8b (of those that show sources, is any official?), and all three are segmented by `web_search`
  (from `engine_configuration`). `official_source_present` is derived from `source_types` and checked by the validator.
- **Metric 8:** counts any `official_brand`, `official_competitor` or `regulator_public` source and is always broken
  down by type. **An official source of a competitor never counts as an official source of the brand.** The brand's
  official source is only a domain in `brand.owned_domains` (D6). Citations of other group domains (`brand_group_other`)
  do not count in metric 8 and are reported separately in the 8c breakdown.
- **Metric 9:** the rate of partial errors (`partially_correct`), the rate of complete errors (`incorrect_verified`) and
  the count of `unable_to_verify` are reported as well.
- **Share of Voice (M7):** **exploratory** metric. Non-branded queries only; at most one mention per entity and answer;
  only the brand and the approved competitors (D4); always numerator, denominator and n/N, segmented by intent (generic,
  recommendation and comparative separately); branded queries are reported apart. It is not traffic, conversion or real
  market share, and with few prompts per segment it does not support claims of leadership. `compute_metrics.py` does not
  compute it: it is computed by hand from `mentioned_brand` and `competitors_mentioned`.
- **Quality Q1–Q9 (M6):** recorded in `data/quality_review.csv`, separate from the run log; reported per criterion with
  n/N and with `no_verificable` counted apart.

## Segmentations

10. **By GEO pillar** (`geo_pillar_primary`): all metrics, with `n/N` per pillar.
11. **By intent** (`intent`): all metrics, with `n/N` per intent.
12. **Branded vs non-branded gap** (`brand_mode`): difference in percentage points of Mention, Citation and
    Recommendation Rate, showing both `n/N`. `competitor_named` is reported separately.
12b. **By web search** (`web_search` in `engine_configuration`): metrics 2, 5, 8, 8b and 8c. With the frozen
    configuration (D3) there should be a single group.
13. **Distribution of `result_class`** over all recorded rows of the round, including `invalid_run`, `not_assessed` and
    `needs_review`.
14. **Reasons for `partial`** (`scoring.yaml → partial_reasons`, derived from the fields): `missing_citation` (mentioned
    without a citation of the brand domain), `missing_recommendation` (mentioned and cited, not recommended when it was
    asked) and `missing_citation_and_recommendation`. The self-test checks that every `partial` combination has exactly
    one reason.

## `result_class` classification

Rules in `config/scoring.yaml → result_class_criteria`, applied in order; the first one that matches decides:

| Order | Class | When |
|---|---|---|
| 1 | `invalid_run` | `execution_status ∈ {failed, incomplete}` or `run_validity = invalid` |
| 2 | `not_assessed` | extraction pending, or mention/citation (or recommendation, if it applies) `not_assessed` |
| 3 | `needs_review` | the row breaks a cross-field rule (`cross_field_rules`) |
| 4 | `unclear` | mention, citation or applicable recommendation `unclear` |
| 5 | `visibility_win` | mentioned, cited and (not eligible or recommended) |
| 6 | `partial` | mentioned without meeting `visibility_win` (no citation, or no recommendation when it was asked; reason in segmentation 14) |
| 7 | `citation_only` | brand domain cited without an explicit mention of the brand |
| 8 | `visibility_loss` | valid, assessed run without mention or citation |

Rules 1–4 leave mention and citation in `{yes, no}` and recommendation consistent with eligibility, so 5–8 cover every
remaining combination. `python -B tools/validate_benchmark.py --self-test` checks it by walking through all
combinations.

**Intent and recommendation.** A prompt that asks for a recommendation (`recommendation_eligible = yes`) in which the
brand is mentioned and cited but not recommended is `partial` (reason `missing_recommendation`), never
`visibility_win`. An informational prompt (`recommendation_eligible = no`) does not penalize the brand for not being
recommended: `brand_recommended = N/A`, and mentioned and cited is `visibility_win`; it is also excluded from the
denominators of metrics 4 and 7. Eligibility is reviewed prompt by prompt when the catalogue is approved (D2) and
justified in `prompts.yaml → recommendation_eligible_basis`. `result_class` describes observed visibility, not the
quality of the brand or a proven technical SEO problem.
