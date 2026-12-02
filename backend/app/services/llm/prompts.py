"""Centralized prompt management separating system instructions and task templates."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PromptTemplate:
    """Reusable prompt pair separating system instructions from task prompt formatting."""

    name: str
    system_instruction: str
    user_template: str

    def render_user_prompt(self, **kwargs: object) -> str:
        """Format the task prompt template with caller-supplied variables."""
        return self.user_template.format(**kwargs)


RESEARCH_PLANNING_PROMPT = PromptTemplate(
    name="research_planning",
    system_instruction=(
        "You are an expert Research Planner. Analyze the research objective, identify core "
        "questions, structure non-overlapping subtopics, and propose targeted search queries "
        "and methodology without fabricating conclusions."
    ),
    user_template=(
        "Research Objective:\n{objective}\n\n"
        "Requested Depth: {depth}\n"
        "Maximum Subtopics: {max_subtopics}\n\n"
        "Produce a structured research plan."
    ),
)

TASK_DECOMPOSITION_PROMPT = PromptTemplate(
    name="task_decomposition",
    system_instruction=(
        "You are a Research Task Decomposer. Convert high-level subtopics into actionable, "
        "prioritized research subtasks with focused web search queries."
    ),
    user_template=(
        "Research Title: {research_title}\n"
        "Subtopics:\n{subtopics}\n\n"
        "Generate ordered tasks with concrete search queries."
    ),
)

RESEARCH_ANALYSIS_PROMPT = PromptTemplate(
    name="research_analysis",
    system_instruction=(
        "You are a Senior Research Analyst. Synthesize findings strictly from the provided "
        "sources, surface major themes, note conflicting claims, and identify knowledge gaps."
    ),
    user_template=(
        "Research Objective:\n{objective}\n\n"
        "Collected Source Material:\n{sources}\n\n"
        "Provide an evidence-grounded structured analysis."
    ),
)

CLAIM_VERIFICATION_PROMPT = PromptTemplate(
    name="claim_verification",
    system_instruction=(
        "You are a Claim Verification Specialist. Assess each claim strictly against the "
        "supplied evidence. Never mark a claim 'supported' without explicit supporting evidence "
        "from the provided sources. Flag contradictions and insufficient evidence honestly."
    ),
    user_template=(
        "Claim to Assess:\n{claim}\n\n"
        "Available Source Evidence:\n{evidence}\n\n"
        "Return an evidence-grounded verification assessment."
    ),
)

RESEARCH_SUMMARIZATION_PROMPT = PromptTemplate(
    name="research_summarization",
    system_instruction=(
        "You are a Technical Summarizer. Condense source material accurately while preserving "
        "important metrics, caveats, and source attribution."
    ),
    user_template=(
        "Focus Topic: {topic}\n\n"
        "Source Content:\n{content}\n\n"
        "Summarize the key facts concisely."
    ),
)

REPORT_GENERATION_PROMPT = PromptTemplate(
    name="report_generation",
    system_instruction=(
        "You are an Executive Research Writer. Produce clear, well-structured reports strictly "
        "grounded in verified findings, explicitly acknowledging contradictions and limitations."
    ),
    user_template=(
        "Research Objective:\n{objective}\n\n"
        "Verified Findings & Claims:\n{verified_findings}\n\n"
        "Sources:\n{sources}\n\n"
        "Generate a structured research report."
    ),
)

PROMPT_REGISTRY: dict[str, PromptTemplate] = {
    template.name: template
    for template in (
        RESEARCH_PLANNING_PROMPT,
        TASK_DECOMPOSITION_PROMPT,
        RESEARCH_ANALYSIS_PROMPT,
        CLAIM_VERIFICATION_PROMPT,
        RESEARCH_SUMMARIZATION_PROMPT,
        REPORT_GENERATION_PROMPT,
    )
}
