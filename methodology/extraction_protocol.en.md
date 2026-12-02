# Extraction and recording protocol

> English translation of [`extraction_protocol.md`](extraction_protocol.md) (the Spanish version is the reference).

The owner runs each prompt in the AI engine and hands the full answer to the extraction assistant (see
`execution_protocol.md`). The assistant turns that material into one row of `data/run_log.csv` following this
procedure. **The original answer is the primary source** of the observed result.

## Minimum input per run

For every prompt run, the owner hands over (format in `data/responses/_response_capture_template.md`):

- `prompt_id` (and, if known, `prompt_version`);
- run date;
- observed configuration (visible model, temporary chat yes/no, web search, language; anything unchecked is reported as
  unchecked);
- incidents or deviations (or "none");
- the complete answer, copied with citations, URLs and source references as they appear.

If any of these is missing, the assistant asks for it before recording. It never fills it in on its own.

## Mandatory procedure

1. **Store the original.** Create `data/responses/{round_id}/{run_id}.md` from the template, with the owner's metadata
   and the pasted answer **unmodified** between the markers `<!-- BENCHMARK:RESPUESTA:INICIO -->` and
   `<!-- BENCHMARK:RESPUESTA:FIN -->` (no corrections, formatting or trimming). The file is never edited afterwards. If
   the owner corrects the capture, `{run_id}_v2.md` is created (the earlier one is kept) and the row is updated with
   `change_type = response_correction`.
2. **Assign the `run_id`.** `R{round}-{prompt_id}-{nn}`, with `nn` = next run number of that prompt in the round. Before
   recording, check whether the round already has a row for that prompt (see "Several runs of the same prompt").
3. **Read the whole answer** before classifying anything.
4. **Extract only facts supported** by the text. If something is not in the answer, it is not recorded as observed.
5. **Mentions.** Identify whether the brand is named in the text (`mentioned_brand`) and which other entities appear.
   Classify each entity with `config/taxonomy.yaml → entity_roles`: only `commercial_competitor` entities go to
   `competitors_mentioned`; regulators, media, comparators and other organizations go to `other_entities_mentioned` with
   their role in brackets. If the only candidate entity is a doubtful competitor, `competitors_mentioned = unclear`
   (reason in `notes`); if there is at least one clear competitor, the clear ones are listed and the doubt goes to
   `notes`. Names use the `canonical_name` from `config/entity_registry.yaml` (aliases resolve to it). An entity that is
   not in the registry, or is `candidate`/`proposed`, is classified by the role definition and added to `review_flags`;
   the assistant then proposes it in the registry (`first_seen_in: response:<run_id>`) for the owner to validate.
6. **Recommendations and positions.** Record `brand_recommended` and `competitors_recommended` only with an explicit
   recommendation (an implicit or doubtful candidate recommendation = `unclear`). Record `brand_position` as an integer
   only if there is an explicit ranking or ordered list; otherwise `N/A`. State the basis (`brand_position_basis`,
   `competitors_recommended_order`). Never assign positions by order of appearance in prose. In a non-eligible prompt, a
   spontaneous recommendation of the brand does not change `brand_recommended` (`N/A`): it is noted in `notes`.
7. **Citations.** Copy every visible URL exactly as it appears (`cited_urls`, with its parameters), its domain without
   `www.` in the same order (`cited_domains`), one `source_types` per URL (`official_brand` only for domains in
   `brand.owned_domains`; `brand_group_other` for those in `brand.group_domains`, which do not count as the main domain)
   and the URLs of the brand's own domains (`brand_url_cited`). `official_source_present` is derived from
   `source_types`. `target_url_cited` is decided by comparing with `target_url_at_run` after the normalization in
   `data_dictionary.yaml → url_normalization` (it ignores `utm_*` and other tracking parameters and the fragment, and
   keeps the other parameters).
8. **Source without URL.** If the answer attributes information to a source without a copyable URL ("according to
   client-a.example", "the brand's website"), the URL is not invented: `cited_brand_domain = unclear` (or
   `official_source_present = unclear` if the source is another possibly official one) and the literal text goes to
   `notes`. Without visible URLs, `cited_brand_domain` can only be `no` or `unclear`.
9. **Separate observation and inference.** `observation_summary` = what the answer says; `evidence_notes` = short literal
   quotes that justify each classification; `diagnosis_hypothesis` = only hypotheses marked as such (or `N/A`). Layers
   are never mixed.
10. **Ambiguities.** Any doubt (an entity that may or may not be a competitor, an implicit recommendation, a source
    without URL, a domain that looks like the brand's group but is not in `brand.group_domains`) is marked `unclear` in
    the affected field where appropriate and described in `review_flags`, with `qc_status = needs_human_review` until the
    owner resolves it. Once resolved, the explanation moves to `notes`, `review_flags = none` and a new version is
    recorded (`change_type = qc_decision`). Every `unclear` needs an explanation in `notes` or `review_flags`.
11. **Absent values.** Apply each field's rule (`config/data_dictionary.yaml → value_semantics`): `no` = assessed and
    absent; `N/A` = does not apply / no value; `unclear` = inconclusive evidence; `not_assessed` = not assessed. Never use
    `N/A` as a wildcard for a whole answer without visibility.
12. **Claim accuracy.** Record `verifiable_claims_present`. `claim_accuracy` stays `not_assessed` (or `N/A` if there are
    no claims): verification is a **separate** step with an external source and a date (`claim_accuracy_protocol.md`). A
    claim is never taken as correct because the model says so.
13. **Classify** `result_class` with `config/scoring.yaml → result_class_criteria`, derive
    `brand_citation_without_mention` and set `primary_run`.
14. **Record with the tool.** Write the row in a temporary JSON file with every column **except** `response_sha256`,
    `response_body_sha256`, `response_text`, `record_version` and `record_updated_at`, and run
    `python -B tools/record_row.py --row row.json --change-type created --reason "..."`. The tool computes those fields
    from the original, validates the whole record and, only if there are no errors, updates `data/run_log.csv` and
    appends the entry to the history. If it rejects the row, nothing was written: fix it and repeat. **`run_log.csv` is
    never edited by hand.**
15. **Validate** with `python -B tools/validate_benchmark.py --self-test`. `qc_status = passed` only without errors and
    with `review_flags = none` (the validator checks it).
16. **Report** to the owner which rows (`run_id` and version) were added or modified, which were left in
    `needs_human_review` and why, and any duplicate warning.
17. **Evaluate quality (M6).** After recording the row, each Q1–Q9 criterion of the prompt (`prompts.yaml →
    quality_criteria`) is evaluated in `data/quality_review.csv`: one row per criterion and run (`review_id`
    QR-R01-nnnn), with `result` (`cumple`, `parcial`, `no_cumple`, `no_aplica`, `no_verificable`), a literal quote from
    the answer in `evidence_quote` (mandatory for `cumple` and `parcial`; the validator checks that it appears in the
    answer) and the references used (`OSnn`, `LCnn`, `CRnn`, `SCnn`, `V-R01-nnnn`). Claims with
    `usable_as_accuracy_criterion = no` in `data/claims_matrix.csv` (e.g. LC06 and LC07, `unable_to_verify`) only admit
    `no_verificable` or `no_aplica`. `owner_review = pending` until the owner reviews it. This record does not modify the
    run log or the original.
18. **Do not compute or publish metrics** until every row of the round has `qc_status = passed` and the validator reports
    no errors. `python -B tools/compute_metrics.py --round R01` enforces that gate (`scoring.yaml → reporting.gate`).

## Default values by run status

The `N/A` values that depend on the catalogue and not on the answer are written the same way in every row:
`brand_recommended = N/A` if `recommendation_eligible = no`, and `target_url_at_run = target_url_cited = N/A` if
`target_url_status_at_run ≠ validated` (`data_dictionary.yaml → value_semantics.config_derived_na`). Copying them is not
inventing data.

| Situation | execution_status | run_validity | extraction_status | primary_run | Content fields | result_class | qc_status |
|---|---|---|---|---|---|---|---|
| Complete answer, protocol followed | `completed` | `valid` | `extracted` | by the rule | assessed (`yes`/`no`/`unclear`) | by rules 4–8 | `passed` or `needs_human_review` |
| Minor documented deviation | `completed` | `partial` | `extracted` | by the rule | assessed | by rules 4–8 | same |
| Serious deviation (reused chat, altered prompt, regenerated) | `completed` | `invalid` | `extracted` | `no` | assessed (do not count) | `invalid_run` | `passed` if correctly recorded |
| Engine error, no answer | `failed` | `invalid` | `not_applicable` | `no` | `not_assessed` (*) | `invalid_run` | `passed` if correctly recorded |
| Truncated answer or partial copy | `incomplete` | `invalid` | `not_applicable` | `no` | `not_assessed` (*); what was seen goes to `observation_summary`/`notes` | `invalid_run` | same |
| Original stored, extraction pending | `completed` | `valid`/`partial` | `pending` | by the rule | `not_assessed` (*) | `not_assessed` | `pending` |

(*) `not_assessed` in the mention, citation, position, competitor, entity, source and claim fields; `brand_recommended =
not_assessed` only if the prompt is eligible; catalogue `N/A` values as above. Without an answer (`failed`):
`response_file`, hashes and `response_text` = `N/A`. `invalid_run` and `not_assessed` rows never enter visibility
metrics (base filter in `scoring.yaml`). The validator includes these canonical rows in its self-test.

## Several runs of the same prompt

- Re-running a prompt creates a new row (next `nn`); it never replaces the earlier one.
- **The first valid run counts**: among the rows of the same `round_id` and `prompt_id` with
  `execution_status = completed` and `run_validity ∈ {valid, partial}`, the one with the lowest `nn` gets
  `primary_run = yes` and the rest `no`. That way nobody can pick the answer they like best. The others are reported as
  variability.
- If a run that counted becomes `invalid`, the change and the `primary_run = yes` of the next valid run are recorded
  together (a JSON list of two rows; the second with `"_change_type": "primary_run_update"`).

## Duplicates

The validator compares `response_body_sha256` (hash of the normalized body, independent of the header and line breaks):

| Case | Result |
|---|---|
| Same `response_file` or same `response_sha256` in two rows | error (blocking) |
| Same answer, same round and same prompt | error: possible double recording |
| Same answer, same round and another prompt | error: possible answer pasted under the wrong prompt |
| Either of the two above with `duplicado_revisado:<run_id of the other row>` in `notes` | warning (the owner confirmed it is legitimate) |
| Same answer in different rounds | warning |

A row is never deleted automatically: a wrong record is fixed with a new version (e.g. `run_validity = invalid` and the
reason in `notes`).

## History and reprocessing

- `data/run_log.csv` always holds the **current version** of each row (highest `record_version`). Every version,
  including the first, has an entry in `data/extraction_history.csv` with the full row (except `response_text`, anchored
  by `response_body_sha256`), the change type (`created`, `extraction`, `correction`, `reclassification`,
  `qc_decision`, `response_correction`, `primary_run_update`), the reason and the changed fields.
- The history is **append-only** and chained: each entry stores the hash of the previous one. Editing or deleting an
  entry, or editing `run_log.csv` without recording the version, is detected by the validator.
- **Reprocessing** an extraction = preparing the corrected row and running `tools/record_row.py` with
  `change_type = reclassification` or `correction`. The original in `data/responses/` is never touched.
- **Rebuilding an earlier version:** `python -B tools/validate_benchmark.py --history R01-G2-003-01` shows each version
  and what changed; the exact row of version *n* is the `row_snapshot_json` of its entry plus the body of its
  `response_file`.

## Traceability

`run_id` → `response_file` + `response_sha256` (file) + `response_body_sha256` (answer) → extracted fields (current row)
→ version history → `qc_status` → `source_validation` (`run_id`) → metrics (`tools/compute_metrics.py`). Every figure in
a report must be reconstructible from these pieces.
