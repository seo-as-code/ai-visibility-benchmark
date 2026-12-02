# AI Visibility Benchmark

**A reproducible, evidence-first methodology to measure how a brand appears in the answers of AI engines (ChatGPT and
similar): whether it is mentioned, cited, recommended, and whether what the engine says about it is accurate.**

> **Status: methodology and tooling complete and tested; shown here with a synthetic example.** The brand (`Client A`,
> `client-a.example`), its competitors and the prompt catalogue are fictional. No real measurement data is published.
>
> *Leer en español: [README.md](README.md).*

---

## Why this project exists

"AI visibility" or GEO (generative engine optimization) is often reported with vague scores: a percentage nobody can
reproduce, a "share of voice" without a unit, or one screenshot of a chatbot answer presented as a trend. Engine answers
are stochastic, depend on configuration (model, web search, memory) and change over time, so a serious measurement needs
the same discipline as any experiment.

This project is that discipline turned into a working system:

- **A protocol**, not a dashboard: how prompts are designed, how they are run, what counts as a valid run and what does
  not.
- **Raw answers are kept as evidence**, hashed, and never edited. Every number can be traced back to the exact answer it
  comes from.
- **Every metric declares its numerator, denominator and exclusions**. "Not assessed", "unclear" and "not applicable"
  are never silently counted as "no".
- **Mention ≠ citation ≠ recommendation ≠ accuracy.** They are measured separately, because a brand can be named without
  being cited, cited without being recommended, or recommended with wrong information.
- **No causal claims.** An AI answer is an observation; hypotheses about why it happened are labelled and require
  validation.

## What it measures

| Metric | Question |
|---|---|
| Mention Rate | In how many valid answers is the brand named? |
| Citation Rate | In how many is the brand's own domain cited as a source? |
| Recommendation Rate | When the user asks for a recommendation, how often is the brand recommended? |
| Target URL Coverage | Is the brand page that should answer the intent actually cited? |
| Competitor Presence / Recommendation Rate | How often do declared competitors appear or get recommended? |
| Official Source Rate (+ answers with visible sources) | Does the answer rely on official sources at all? |
| Claim Accuracy Issue Rate | Of the verifiable claims checked against current sources, how many are wrong or partly wrong? |
| Quality Q1–Q9 | Is the answer actually good for the user (correct channel, safe steps, current figures, sources, completeness)? |

Every result is also classified into one of eight deterministic classes (`visibility_win`, `partial`, `citation_only`,
`visibility_loss`, `unclear`, `not_assessed`, `needs_review`, `invalid_run`), segmented by intent, GEO pillar (entity,
extractability, evidence, consensus) and branded vs non-branded prompts. Details:
[`methodology/metric_definitions.en.md`](methodology/metric_definitions.en.md).

## How it works

```mermaid
flowchart LR
    A["Decisions D1–D6<br/>scope · prompts · engine config<br/>competitors · target URLs · domains"] --> B["Versioned prompt catalogue<br/>(approved, frozen per round)"]
    B --> C["Manual execution<br/>one new temporary chat per prompt<br/>frozen engine configuration"]
    C --> D["Raw answer stored<br/>unmodified + sha256"]
    D --> E["Extraction<br/>60-column data dictionary<br/>append-only history"]
    E --> F["Validator<br/>cross-field rules · duplicates<br/>primary run · quality gate"]
    F --> G["Metrics<br/>n/N with explicit exclusions"]
    F --> H["Claim verification<br/>against current sources"]
    F --> I["Quality review Q1–Q9"]
    G --> J["Diagnosis<br/>observation → evidence → hypothesis<br/>→ validation → recommendation"]
    H --> J
    I --> J
```

1. **Decide before measuring** ([`config/decisions.yaml`](config/decisions.yaml)): scope, prompt design, exact engine
   configuration, reference competitors, target URLs and owned domains. Nothing runs until they are approved.
2. **Design prompts** with an explicit intent, brand mode, GEO pillar, hypothesis and success criterion
   ([`prompts/`](prompts)).
3. **Run manually** following [`methodology/execution_protocol.en.md`](methodology/execution_protocol.en.md): one new
   temporary chat per prompt, exact text, no regeneration, the configuration recorded on every run. Only the **first
   valid run** of each prompt counts, so nobody can pick the answer they like.
4. **Extract and record** following [`methodology/extraction_protocol.en.md`](methodology/extraction_protocol.en.md):
   only facts supported by the answer, recorded through `tools/record_row.py`, which hashes the original, validates the
   whole log and appends every version to a chained, append-only history.
5. **Validate and compute**: `tools/validate_benchmark.py` checks every rule; `tools/compute_metrics.py` refuses to
   publish metrics while any row is pending review.
6. **Verify claims and quality** separately ([`claim_accuracy_protocol`](methodology/claim_accuracy_protocol.en.md),
   [`quality_rubric`](methodology/quality_rubric.en.md)), then **diagnose** with the five-layer framework
   ([`diagnostic_framework`](methodology/diagnostic_framework.en.md)).

## What makes it rigorous

| Topic | How it is handled |
|---|---|
| Reproducibility | Frozen engine configuration per round; temporary chats; exact prompt text; catalogue and methodology versions recorded on every row |
| Cherry-picking | Only the first valid run of each prompt counts (`primary_run`); re-runs are reported as variability |
| Evidence integrity | Original answers are never edited; file and body hashes; corrections create new versions; tampering with the history or the log is detected |
| Honest denominators | `unclear`, `not_assessed`, `unable_to_verify` and `N/A` are excluded and counted, never treated as `no`; warnings when `N < 5` |
| Separation of layers | Observation, evidence, hypothesis, validation and recommendation are recorded separately |
| Accuracy | Claims are checked against current external sources with a date; "could not verify" is never "wrong" |
| Quality gate | Metrics are not computed while any row is pending, flagged for review or failing validation |
| Tested | 52 regression tests on temporary copies with synthetic data, plus a validator self-test that walks every class combination |

## Repository map

```text
config/          decisions (D1–D6), entity registry, taxonomy, scoring rules, 60-column data dictionary
prompts/         synthetic example catalogue + writing and approval rules
methodology/     execution, extraction, metrics, claim accuracy, quality rubric, diagnosis (ES + EN)
tools/           validate_benchmark.py · record_row.py · compute_metrics.py
tests/           regression tests (unittest), synthetic data only
data/            empty run log, history, quality review and validation templates; claims matrix example
reports/         baseline, citation-gap and action-plan templates
```

## Quickstart

Requires Python ≥ 3.11 and PyYAML. No account, API key or network access is needed.

```bash
python -m pip install -r requirements.txt
python -B tools/validate_benchmark.py --self-test     # validator + self-test of every rule
python -B -m unittest discover -s tests               # 52 regression tests (temporary copies, synthetic data)
python -B tools/compute_metrics.py --round R01        # metrics (none yet: the example log is empty)
```

## Scope and limits

- It measures **observed visibility in AI answers**, not traffic, leads, sales or ROI.
- Manual execution means small samples and high variability: results are observations, not representative of every user
  or engine.
- Comparisons and recommendations between brands are exploratory: they do not support claims of leadership or market
  share.
- The methodology files and the data dictionary are written in Spanish (field names and values are in English); the
  methodology has full English translations (`*.en.md`).

## Related projects

- **[Agentic SEO Toolkit](https://github.com/seo-as-code/agentic-seo-toolkit)**: an evidence-first platform for SEO, GEO and AI-visibility audits; this methodology
  is the reference for its future AI-visibility domain.
- **[Glassbox AI Search](https://github.com/seo-as-code/glassbox-ai-search)** (formerly "AI Search Diagnostic Lab"): a controlled research lab on how evidence is
  retrieved and used by AI search systems; the glass-box side.
- **[GEO case study](https://github.com/seo-as-code/geo-ai-visibility-case-study)**: the first real-world application of this protocol (then called "GEO Gauntlet") to a
  B2B SaaS, with 51 prompts on ChatGPT.

## Author and licence

Designed and built by **Emanuel (SEO as Code)**, with an AI coding assistant (Claude Code) used under explicit human
review.

Copyright © 2026. All rights reserved. Published so that the methodology and code can be read and evaluated; not
licensed for reuse. See [`LICENSE`](LICENSE).
