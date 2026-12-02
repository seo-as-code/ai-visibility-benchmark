# Prompt catalogue

> *Español: [prompts_catalog_es.md](prompts_catalog_es.md).*

`prompts.yaml` is a **synthetic example catalogue**: fictional brand `Client A`, two illustrative examples (`EX-001`,
`EX-002`) and six sample prompts in `pending_review`. None of them is executable. A real project writes its own
catalogue with these rules and approves it (D2) before round 1.

## Fields of each prompt

Full schema in `prompts.yaml → field_schema`.

| Need | Field |
|---|---|
| Unique identifier | `id` (+ `version`) |
| Exact text | `prompt_text` |
| Main intent and context | `intent`, `user_need`, `user_context` |
| Product or journey | `product_area` (the one approved in D1) |
| Brand mode | `brand_mode` |
| Main GEO pillar | `geo_pillar_primary` (+ `geo_pillars_secondary`) |
| Recommendation eligibility and its justification | `recommendation_eligible`, `recommendation_eligible_basis` |
| Target URL | `target_url`, `target_url_status` (D5) |
| Source or evidence used to propose it | `design_evidence` |
| Hypothesis | `expected_observation` |
| Success criterion | `success_criterion` |
| Why it matters | `why_it_matters` |
| Difficulty | `difficulty` |
| Status | `status`: `draft`, `pending_review`, `approved`, `retired` |
| Quality criteria | `quality_criteria` (Q1–Q9 in `methodology/quality_rubric.md`) |
| Catalogue version | `catalog_version` (file header) |

## Group design (example)

Six groups of eight prompts (48), each with its topics (`config/taxonomy.yaml → security_topics`), intents and an
explicit mix of branded and non-branded prompts. Comparisons and recommendations are treated as **exploratory**: they
do not support conclusions about leadership or market share. Query contexts: `branded`, `generico` (generic),
`comparativo` (comparative), `recomendacion` (recommendation) (`config/taxonomy.yaml → query_contexts`).

## Writing rules

- Natural register of a real user, in the project's language and market.
- One prompt = one need. No formatting instructions ("answer in a table") unless they are part of the real need.
- Do not lead the answer (avoid "why is Client A the best…?").
- In `non_branded` prompts, name no entity at all.
- Document `user_need`, `expected_observation` and `why_it_matters` for every prompt.
- `target_url` stays `null` and `pending_validation` until the page is checked manually. Never invent URLs.
- Changing `target_url` (or any `prompt_text`) requires bumping `catalog_version`. Every run records `catalog_version`,
  `target_url_at_run` and `target_url_status_at_run`, so the expected URL of each round stays traceable.
- `recommendation_eligible` is a configuration boolean (`true`/`false`); in the CSV it is written `yes`/`no`.
- Avoid redundancy: two prompts with the same intent and need must justify their difference.

## Approval flow

1. Write prompts with `status: draft`; when finished they move to `pending_review`.
2. Owner review: intent, pillar, brand mode, absence of bias, ID uniqueness, hypothesis and success criterion.
3. Validate `target_url` where it applies.
4. Move to `status: approved` and freeze the catalogue for the round (`catalog_status: approved`).
5. Any later text change bumps `version`; a retired prompt moves to `retired` (it is never deleted).
