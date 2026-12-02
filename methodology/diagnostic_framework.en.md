# GEO/SEO diagnostic framework

> English translation of [`diagnostic_framework.md`](diagnostic_framework.md) (the Spanish version is the reference).

## Mandatory separation

Every finding is documented in five layers:

1. **Observation:** what happened in the answer and what was recorded (`observation_summary` and classified fields).
2. **Evidence:** prompt, original answer (`response_file` + `response_sha256`), literal quote (`evidence_notes`), cited
   URL, domain, date or other observable proof (`run_id`).
3. **Hypothesis:** a possible explanation, explicitly **not confirmed**.
4. **Required validation:** what to check to confirm or discard it.
5. **Recommendation:** an action proposed only if the evidence supports it.

An AI answer is never enough to label a cause as confirmed. The absence of a mention does not prove a technical SEO
problem. No causality is claimed between a content change and a model answer.

## Analysis flow

1. Describe the observed pattern (only rows with `qc_status = passed`).
2. Identify the affected prompts and their denominators (`n/N`).
3. Review the full answer and the cited sources.
4. Identify the brand page that should answer the intent, if it can be validated.
5. Review the public page and how well it fits the intent; never assume a technical problem without checking it.
6. Compare with the competitor sources/URLs the model used.
7. Assign cause hypotheses and confidence (`low`, `medium`, `high`) with a justification.
8. Define the checks needed to validate it.
9. Propose an action only if the evidence justifies it.
10. Assign a priority according to potential impact, effort, risk and dependencies.
11. Define the KPI that will be observable in the next benchmark round.
12. Record the limitations caused by the lack of search-console, analytics and business data.

## Hypothesis areas (research categories, not automatic diagnoses)

| Code | Area | Research question |
|---|---|---|
| `H-ENT` | Entity | Is the brand identified unambiguously? |
| `H-COV` | Content coverage | Is there public content that answers the need? |
| `H-MAP` | Intent–URL mapping | Is there a clear URL for that intent? |
| `H-EXT` | Extractability | Is the information concrete, structured and citable? |
| `H-EVI` | External evidence | Which third-party sources support the brand or its competitors? |
| `H-CON` | Consensus | Do the description and conditions match across sources? |
| `H-FRE` | Freshness | Is the available information current and dated? |
| `H-RET` | Retrieval | Does the engine seem unable to access the page (without confirming it)? |
| `H-ENG` | Engine limitation | Is the behaviour specific to the engine or to its configuration? |

## Hypothesis confidence

- `low`: a single case or indirect evidence.
- `medium`: a pattern across several prompts with consistent observable evidence.
- `high`: a repeated pattern + independent checking of the page/source that supports it.

## Priority

- `P0`: claim-accuracy risk, material error or critical trust problem **confirmed**.
- `P1`: high potential-impact opportunity with enough evidence and a viable action.
- `P2`: secondary improvement or hypothesis that needs further validation.
- `pending_validation`: not enough evidence or context to prioritize.

## Using `result_class` in the diagnosis

| Class | Reading for the diagnosis |
|---|---|
| `visibility_win` | Brand mentioned and cited (and recommended when it was asked). |
| `partial` | Brand mentioned, but without a citation of its domain or without a recommendation when it was asked. Read by reason (`scoring.yaml → partial_reasons`): `missing_citation` → check `H-MAP`, `H-EXT`; `missing_recommendation` → check `H-EVI` and consensus; `missing_citation_and_recommendation` → both. |
| `citation_only` | Brand domain cited without the text naming the brand. An independent observation: the page is retrieved but the entity is not attributed. Check `H-ENT`. |
| `visibility_loss` | Valid, assessed run without mention or citation. Check `H-COV`, `H-MAP`, `H-EVI`, `H-RET`. It does not prove a technical problem. |
| `unclear` | Ambiguous evidence: not used for hypotheses until resolved. |
| `not_assessed` | Not assessed: nothing is inferred. |
| `needs_review` | Contradictory combination: fix the extraction before analysing. |
| `invalid_run` | Failed, incomplete or invalid run: reported as a protocol incident, **never** as a loss of visibility. |

Full rules and order of application: `config/scoring.yaml → result_class_criteria` and
`methodology/metric_definitions.en.md`.
