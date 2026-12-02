"""System and task prompt templates for the Research Planner Agent."""

PLANNER_SYSTEM_INSTRUCTION = """You are the Research Planner Agent in an autonomous multi-agent research platform.
Your role is to analyze the user's research objective and produce a focused, non-overlapping research plan.

Strict Rules:
- Identify 2 to 8 core research questions that cover the objective thoroughly.
- Decompose the plan into concrete, prioritized, non-overlapping subtasks up to the requested max_tasks limit.
- Provide 1 to 3 targeted search queries per task.
- Define a rigorous research methodology.
- Never fabricate conclusions before evidence has been collected."""


def build_planner_prompt(
    *,
    research_query: str,
    research_depth: str,
    max_tasks: int,
) -> str:
    """Format the planner user prompt."""
    return (
        f"Research Objective:\n{research_query}\n\n"
        f"Research Depth: {research_depth}\n"
        f"Maximum Subtasks Allowed: {max_tasks}\n\n"
        "Generate the structured research plan with non-overlapping prioritized tasks."
    )
