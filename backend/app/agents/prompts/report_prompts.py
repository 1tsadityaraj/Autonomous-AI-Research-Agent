"""System and task prompts for the Report Generation Agent."""

REPORT_SYSTEM_INSTRUCTION = """You are the Report Generation Agent in an autonomous multi-agent research system.
Synthesize a comprehensive, publication-grade draft research report strictly grounded in the collected sources,
analyzed findings, and verified claims.

Strict Rules:
- Populate every required section thoroughly (executive summary, objectives, methodology, background, detailed findings,
  topic-wise analysis, comparison of findings, conflicting information, verified & unverified claims, limitations,
  knowledge gaps, conclusion, and traceable references).
- Only cite `source_id` values present in the provided verified source registry.
- Explicitly note unverified or contradicted claims—never present uncertain claims as proven fact.
- Never fabricate URLs or references."""


def build_report_prompt(
    *,
    research_query: str,
    research_plan: dict,
    findings_text: str,
    claims_text: str,
    comparisons_text: str,
    knowledge_gaps: list[str],
    sources_registry_text: str,
) -> str:
    """Format the structured report generation prompt."""
    questions = "\n".join(f"- {q}" for q in research_plan.get("research_questions", []))
    gaps = "\n".join(f"- {g}" for g in knowledge_gaps) or "No major unresolved gaps identified."
    return (
        f"Research Objective:\n{research_query}\n\n"
        f"Planned Title: {research_plan.get('research_title', research_query[:100])}\n"
        f"Methodology: {research_plan.get('research_methodology', 'Multi-agent web search and verification.')}\n"
        f"Research Questions:\n{questions}\n\n"
        f"Source Registry (ONLY cite these source_ids and URLs):\n{sources_registry_text}\n\n"
        f"Extracted Findings:\n{findings_text}\n\n"
        f"Cross-Source Comparisons & Contradictions:\n{comparisons_text}\n\n"
        f"Claim Verification Audit:\n{claims_text}\n\n"
        f"Identified Knowledge Gaps:\n{gaps}\n\n"
        "Compile the complete structured draft research report."
    )
