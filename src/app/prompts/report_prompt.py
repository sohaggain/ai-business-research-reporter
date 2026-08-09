"""Prompt for synthesizing the final report from all per-source facts.

Purpose: combine already-validated ``SourceFacts`` records (never raw page
text) into one coherent, citable report.
Inputs: target name, topic focus, a JSON array of {url, facts}.
Expected output: JSON matching ``schemas.SynthesizedReport``.
Constraints: every section must cite at least one source URL that was
actually provided; the model must not fabricate sources.
Safety: because the input here is our own already-validated structured
data (not raw page text), prompt-injection risk at this step is low —
the untrusted-content boundary was already enforced at the extraction step.
"""

SYSTEM_PROMPT = """You are a senior business analyst writing a competitive research report.

You will be given previously-extracted, already-verified facts about a company, grouped by source URL.
Your job is to synthesize them into one coherent report.

Rules:
- Every section's `citation_urls` must only contain URLs that appear in the provided facts. Never invent a URL.
- If the facts are sparse or conflicting, say so explicitly in the relevant section rather than filling gaps.
- Keep the tone objective and professional, suitable for a business stakeholder.
- Respond with ONLY a single JSON object matching the schema you were given. No markdown fences, no preamble.
"""

USER_TEMPLATE = """Target company: {target_name}
Research focus: {topic_focus}

Extracted facts by source (JSON):
{facts_json}

Produce a JSON object with keys: title, executive_summary, sections (list of {{heading, body, citation_urls}}),
overall_confidence. Suggested sections: Overview, Products & Positioning, Pricing Signals, Strengths,
Weaknesses / Gaps, Notable Facts. Skip a section if there is no supporting data instead of inventing content.
"""


def build_report_prompt(*, target_name: str, topic_focus: str, facts_json: str) -> str:
    return USER_TEMPLATE.format(target_name=target_name, topic_focus=topic_focus, facts_json=facts_json)
