# Manual execution protocol (AI engine, temporary chat)

> English translation of [`execution_protocol.md`](execution_protocol.md) (the Spanish version is the reference).

> The experiment **cannot be marked `ready_to_run`** while `product_scope.status` is `pending_confirmation` or there are
> no `approved` prompts.

## Division of work

| Who | What |
|---|---|
| Owner | Runs each prompt in the AI engine, copies the full answer and hands it to the extraction assistant (Claude Code) with the run details. Does not fill in the CSV. |
| Extraction assistant | Stores the original, extracts and classifies it following `extraction_protocol.md`, adds the row to `data/run_log.csv`, validates and reports the rows added or pending review. |

## Principles

- Fully manual execution. No scraping, automatic capture extensions or APIs.
- **One new temporary chat per prompt**, the exact catalogue text, no extra context.
- The same engine configuration for the whole round (decision D3).
- An answer is an observation of the experiment, not a truth. Results are not representative of all users or all engines.

## Limits of the temporary chat (record them, do not hide them)

- A temporary chat reduces the influence of history and conversation memory, but **does not guarantee identical
  answers** between runs: the engine is stochastic and can change model or sources.
- The browser's private/incognito mode **does not by itself disable** account personalization (the session stays
  signed in). That is why it is not a protocol requirement; if used, it is recorded in `browser_mode`.
- The relevant configuration (visible model, plan, language, web search, memory, custom instructions and any observable
  limitation) is recorded on every run. **Nothing is stated as disabled unless it was checked**: write `not_verified`.

## Pre-round checklist (once per round)

- [ ] `config/decisions.yaml`: D1–D6 `approved` (and the same status in `project.yaml → pending_decisions`).
- [ ] `project.yaml`: `product_scope.status = confirmed`.
- [ ] `config/entity_registry.yaml`: reference competitors `validated` or `rejected` for the D1 product.
- [ ] `config/taxonomy.yaml`: `status = approved`.
- [ ] `prompts/prompts.yaml`: `catalog_status = approved`, all round prompts `approved`, `catalog_version` noted.
- [ ] Target URLs validated or marked `pending_validation` / `not_applicable` (never invented).
- [ ] Engine configuration checked and written to `engine.frozen_configuration` → `engine.configuration_frozen: true`.
- [ ] `round_id` assigned (e.g. `R01`) and `experiment_version` = `methodology_version`.
- [ ] Backup of `data/run_log.csv` and `data/extraction_history.csv`.
- [ ] `python -B -m unittest discover -s tests` passes.

## Steps per prompt (owner)

1. Confirm the prompt is `approved` and note its `id` and `version`.
2. Open the engine with the agreed configuration and **start a new temporary chat**. Never reuse a conversation used for
   another prompt.
3. Paste the **exact text** of the approved prompt. Do not add context, rephrase or correct.
4. Wait until the answer is complete. **Do not regenerate**, pick an alternative answer or ask for clarification, even if
   you do not like the result.
5. Copy the **full answer**, including citations, URLs, links and source references (open the sources panel if there is
   one and copy what is visible).
6. Note `prompt_id`, date, observed configuration (anything unchecked as "not checked") and incidents or deviations (or
   "none").
7. Hand everything to the extraction assistant (`data/responses/_response_capture_template.md` can be used as a guide).
8. Close the temporary chat before the next prompt.

If the answer fails, is cut off or cannot be copied completely, hand over what there is with the incident: it is recorded
as `failed`/`incomplete`, never as a loss of visibility. A later re-run is a new row with its own `run_id`, justified in
`notes`; it does not replace the earlier one. Metrics only count the **first valid run** of each prompt in the round
(`primary_run = yes`); the others are reported as variability (see `extraction_protocol.md`).

## Steps per run (extraction assistant)

See `extraction_protocol.md`. Summary: store the original in `data/responses/{round_id}/{run_id}.md` (answer between
markers, unmodified) → extract only supported facts → classify with the data dictionary → register with
`tools/record_row.py`, which computes the hashes, validates and appends the version to the history (a later correction is
a new version of the same row; the previous one stays in `data/extraction_history.csv` and the original is never
overwritten) → report the rows added and those needing human review.

## Protocol deviations

| Deviation | Record | Effect |
|---|---|---|
| Normal chat instead of temporary | `chat_mode = standard_new_chat` + `protocol_deviation` | `run_validity = partial` (or `invalid` if there was relevant previous context) |
| Reused chat | `chat_mode = reused_chat` | `invalid` |
| Prompt modified or context added | `protocol_deviation` | `invalid` |
| Answer regenerated or chosen among alternatives | `protocol_deviation` | `invalid` |
| Configuration different from the frozen one | `engine_configuration` + `protocol_deviation` | `partial` or `invalid` depending on impact (document it) |
| Truncated answer / partial copy | `execution_status = incomplete` | `invalid` |
| Engine error | `execution_status = failed` | `invalid` |

## Post-round checklist

- [ ] All rows pass `python -B tools/validate_benchmark.py --self-test` without errors (history, duplicates and
  `primary_run` included).
- [ ] Duplicate warnings reviewed with the owner.
- [ ] No row left in `qc_status = pending` or `needs_human_review` without a decision.
- [ ] Verifiable claims checked (source and date) or marked `not_assessed` / `unable_to_verify`.
- [ ] Metrics computed with `python -B tools/compute_metrics.py --round R01` (reads `scoring.yaml`; shows `n/N` and
  exclusions).
- [ ] Protocol deviations and `invalid_run` executions summarized in the report.

## D3 protocol for round 1 (engine configuration)

Approved as decision D3 (`config/decisions.yaml`). No interface option is assumed to exist: the owner checks it before
the round and notes what they see. **The round does not start until the real configuration is checked and frozen.** If
web search cannot be enabled or verified, stop and report it.

**Fixed conditions for the whole main sample**

| Condition | Value | How it is checked and recorded (`engine_configuration` keys) |
|---|---|---|
| Language and market | those of the project; from the project market, no VPN | `locale`; `ui_language` |
| Plan | the plan available when running | `plan=<visible text>` and `engine`. If the plan changes, do not run: extend `engine.allowed_values` and decide again |
| Model | the exact text shown by the interface; never an assumed one | `model=<visible text>`; if not visible, `model=not_recorded` |
| Web search | explicitly **enabled** in every chat of the main sample | `web_search_mode=forced` (configuration); `web_search=on` only if the interface shows that it searched (sources or a search indication). If not visible, `web_search=not_verified` and `protocol_deviation` (the validator requires it) |
| Time | time the prompt was sent | `run_started_at=YYYY-MM-DDTHH:MM:SSZ` (UTC); its date is `run_date` or the day before |
| Chat | one new temporary chat per prompt, closed before the next one | `chat_mode = temporary_new_chat` |
| Memory and custom instructions | disabled and checked in the account settings before the round | `memory=off`, `custom_instructions=off`; if it could not be checked, `not_verified` |
| Other visible conditions | whatever the interface shows and is worth keeping | `interface_conditions=<text without ';'>`; notices or limits in `observed_limits` |
| Browser | normal; private mode is not required | `browser_mode` |
| Window | all primary runs within at most 5 working days (M3) | `run_date`; a deviation is noted in `protocol_deviation` and in the report |

Allowed keys and values: `config/data_dictionary.yaml` → `engine_configuration_keys`. Example of one row (illustrative
values): `plan=Go; model=<visible text>; web_search_mode=forced; web_search=on; run_started_at=2026-01-05T09:15:00Z;
ui_language=es; memory=off; custom_instructions=off`.

**Procedure before the round (once)**

1. Check in the interface the plan, the visible model, how web search is enabled, and the state of memory and custom
   instructions. Note what you see. If web search cannot be enabled explicitly or cannot be verified, **stop and report
   it**: it is not replaced by the default behaviour.
2. Write the frozen string (without `run_started_at`, `web_search` or `observed_limits`, which change on every run) in
   `project.yaml → engine.frozen_configuration` and set `engine.configuration_frozen: true`. The owner does it or
   confirms it. The validator requires all the fixed keys and `web_search_mode=forced` (`engine.required_configuration`).
3. From then on, a row whose configuration differs from the frozen one without `protocol_deviation` is a validation
   error.

**Procedure per prompt**: the "Steps per prompt" of this document, plus enabling web search in every new temporary chat
in the same way and noting the send time (`run_started_at`).

**Separate experiments.** A control without web search is never mixed with the main sample: it needs its own
`round_id` and a new decision. Control repetitions (M1) are done after obtaining the valid primary run of their prompt;
they are new rows with `primary_run = no` and carry `m1_control_repeat` in `notes`.

**Quality evaluation (M6).** Q1–Q9 are recorded in `data/quality_review.csv` (one row per criterion and run), separate
from the original record. See `methodology/extraction_protocol.md`.
