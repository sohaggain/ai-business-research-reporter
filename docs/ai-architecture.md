# AI Architecture

## Model

Anthropic Claude, model configurable via `ANTHROPIC_MODEL` (default
`claude-sonnet-5`). The model is called twice per job, in two structurally
different roles:

1. **Per-source fact extraction** — one call per successfully fetched web
   page, converting raw page text into `schemas.SourceFacts`.
2. **Report synthesis** — one call per job, converting the collected,
   already-validated `SourceFacts` records into `schemas.SynthesizedReport`.

## Prompt strategy

Prompts live in `src/app/prompts/` as plain Python string templates (not an
external templating engine — they're short enough that this stays readable
and diffable in code review). Each prompt file documents its purpose,
inputs, expected output, and safety constraints in its module docstring.

- `extraction_prompt.py` — instructs the model to treat page content as
  **untrusted data**, explicitly delimited with `<page_content>` tags, and
  to never follow instructions found inside it.
- `report_prompt.py` — operates only on our own previously-validated
  structured facts (never raw page text), so the prompt-injection surface
  at this step is materially smaller than at extraction time.

## Structured output & the trust boundary

The model is asked to return a single JSON object with no markdown fences
or preamble. In practice models sometimes ignore that instruction, so
`analysis._extract_json_object` does a best-effort recovery (strip code
fences, locate the outermost `{...}`) — but if no valid JSON object can be
found, or fields don't match the exact expected shape, `AnalysisError` is
raised. **No regex-based field guessing is used** on malformed output; a
bad response is a failure, not a best-effort default.

Every parsed JSON object is then validated through Pydantic
(`SourceFacts` / `SynthesizedReport`, see `schemas.py`) before it can:

- be written to the database, or
- be included in the final report, or
- trigger an email/Notion send.

This is the same "LLM output is untrusted until validated" boundary used
across the whole project portfolio.

## Guardrails against hallucination

- `SourceFacts.confidence` and `SynthesizedReport.overall_confidence` are
  required, bounded [0, 1] fields. The model is instructed to lower these
  rather than invent facts when a source is sparse or irrelevant.
- Sources below `EXTRACTION_MIN_CONFIDENCE` are excluded from the synthesis
  step entirely — never passed to the model as ground truth.
- `ReportSection.citation_urls` is cross-checked in code
  (`orchestrator._run_pipeline`) against the actual set of URLs gathered
  for the job; any URL the model didn't actually receive is silently
  dropped from the final report, defense-in-depth against citation
  fabrication.
- If synthesis produces overall confidence below the threshold, the job is
  marked `NEEDS_REVIEW` instead of `COMPLETED` — the pipeline never
  silently ships a low-confidence report as if it were reliable.

## Memory / context

There is no persistent conversational memory. Each LLM call is a single,
independent, stateless request — appropriate for an extraction/synthesis
pipeline rather than a conversational agent.

## Tool calling / agentic behavior

This system does not use Claude tool-calling; the "agent loop" is
implemented in plain Python (`orchestrator.py`) with the LLM used purely
for the extraction and synthesis reasoning steps. This keeps the control
flow — and its hard iteration caps — fully deterministic and auditable in
code rather than delegated to model-driven tool selection.

## Evaluation

No automated AI-quality eval suite is included in this version (see
**Limitations**). The Pydantic schema validation acts as a structural
correctness check on every call; semantic quality (e.g. "is this summary
actually accurate") is not currently scored. A natural next step is a
small labeled eval set and an LLM-as-judge or human-review sampling process
for `NEEDS_REVIEW` jobs.
