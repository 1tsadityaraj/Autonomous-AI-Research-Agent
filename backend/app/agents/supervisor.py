"""Research Supervisor Agent evaluating coverage, verification, and loop bounds."""

from typing import Any, Literal
from uuid import UUID

from app.agents.checkpointing import (
    AgentRuntimeContext,
    finish_agent_execution,
    start_agent_execution,
    update_session_status,
)
from app.agents.state import ResearchState
from app.db.models import ResearchTask


def compute_research_quality_score(state: ResearchState) -> float:
    """Compute a deterministic quality score [0.0, 1.0] from actual collected evidence."""
    tasks = list(state.get("research_tasks") or [])
    sources = list(state.get("collected_sources") or [])
    findings = list(state.get("research_findings") or [])
    claims = list(state.get("verified_claims") or [])
    gaps = list(state.get("knowledge_gaps") or [])

    if not sources or not findings:
        return 0.1 if tasks else 0.0

    completed_tasks = sum(1 for t in tasks if t.get("status") == "completed")
    task_score = completed_tasks / max(1, len(tasks))

    unique_domains = {s.get("domain") for s in sources if s.get("domain")}
    target_domains = max(2, min(4, len(tasks) or 2))
    diversity_score = min(1.0, len(unique_domains) / target_domains)

    if claims:
        weighted_claims = sum(
            1.0
            if c.get("verification_status") == "supported"
            else 0.6
            if c.get("verification_status") == "partially_supported"
            else 0.4
            if c.get("verification_status") == "contradicted"
            else 0.0
            for c in claims
        )
        verification_score = weighted_claims / len(claims)
    else:
        verification_score = 0.2

    gap_penalty = min(1.0, len(gaps) * 0.25)
    coverage_score = max(0.0, 1.0 - gap_penalty)

    score = (
        0.25 * task_score
        + 0.25 * diversity_score
        + 0.35 * verification_score
        + 0.15 * coverage_score
    )
    return round(min(1.0, max(0.0, score)), 4)


def build_supervisor_node(ctx: AgentRuntimeContext):
    """Create the async supervisor evaluation node bound to runtime dependencies."""

    async def supervisor_node(state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        session_uuid = UUID(session_id)
        iteration = state.get("iteration_count", 1)
        max_iterations = state.get("maximum_iterations", 2)
        max_tasks = state.get("maximum_tasks", 5)
        max_queries = state.get("maximum_queries", 12)
        threshold = ctx.settings.agent_quality_threshold

        tasks = list(state.get("research_tasks") or [])
        queries = list(state.get("search_queries") or [])
        sources = list(state.get("collected_sources") or [])
        claims = list(state.get("verified_claims") or [])
        gaps = list(state.get("knowledge_gaps") or [])

        with ctx.session_factory() as db:
            exec_id = start_agent_execution(
                db,
                session_id=session_uuid,
                agent_name="supervisor",
                input_data={
                    "iteration": iteration,
                    "max_iterations": max_iterations,
                    "sources_count": len(sources),
                    "claims_count": len(claims),
                    "knowledge_gaps_count": len(gaps),
                },
            )

        quality_score = compute_research_quality_score(state)

        unverified_claims = [
            c["claim_text"]
            for c in claims
            if c.get("verification_status") in {"unverified", "insufficient_evidence"}
        ]
        needs_more_evidence = (
            quality_score < threshold
            or len(sources) == 0
            or bool(gaps)
            or bool(unverified_claims)
        )
        within_budgets = (
            iteration < max_iterations
            and len(tasks) < max_tasks
            and len(queries) < max_queries
        )

        follow_up_tasks: list[dict[str, Any]] = []
        follow_up_queries: list[str] = []

        if needs_more_evidence and within_budgets:
            remaining_task_slots = max(1, min(2, max_tasks - len(tasks)))
            remaining_query_slots = max(1, max_queries - len(queries))
            targets = gaps[:remaining_task_slots] or [
                f"Verify claim: {c[:140]}" for c in unverified_claims[:remaining_task_slots]
            ]
            if not targets and len(sources) == 0:
                targets = [state["research_query"]]

            next_order = len(tasks) + 1
            with ctx.session_factory() as db:
                for idx, target in enumerate(targets[:remaining_task_slots]):
                    if len(follow_up_queries) >= remaining_query_slots:
                        break
                    query_str = f"{state['research_query'][:80]} {target[:120]}".strip()
                    db_task = ResearchTask(
                        session_id=session_uuid,
                        title=f"Follow-up: {target[:220]}",
                        description=f"Targeted follow-up research to address gap: {target}",
                        task_order=next_order + idx,
                        status="pending",
                        assigned_agent="web_researcher",
                    )
                    db.add(db_task)
                    db.flush()
                    follow_up_tasks.append(
                        {
                            "id": str(db_task.id),
                            "title": db_task.title,
                            "description": db_task.description,
                            "task_order": db_task.task_order,
                            "status": "pending",
                            "assigned_agent": db_task.assigned_agent,
                            "search_queries": [query_str],
                            "priority": 1,
                        }
                    )
                    follow_up_queries.append(query_str)

                db.commit()
                if follow_up_tasks:
                    update_session_status(
                        db,
                        session_uuid,
                        total_tasks=len(tasks) + len(follow_up_tasks),
                    )

        decision: Literal["research", "report"] = (
            "research" if follow_up_tasks else "report"
        )
        if decision == "research":
            rationale = (
                f"Quality score {quality_score:.2f} below threshold {threshold:.2f} or gaps remain; "
                f"scheduled {len(follow_up_tasks)} follow-up task(s) (iteration {iteration}/{max_iterations})."
            )
        elif not within_budgets and needs_more_evidence:
            rationale = (
                f"Budget reached (iteration {iteration}/{max_iterations}, tasks {len(tasks)}/{max_tasks}); "
                f"proceeding to report with quality score {quality_score:.2f}."
            )
        else:
            rationale = f"Research coverage sufficient (quality score {quality_score:.2f}); proceeding to report."

        with ctx.session_factory() as db:
            finish_agent_execution(
                db,
                exec_id,
                status="completed",
                output_data={
                    "quality_score": quality_score,
                    "decision": decision,
                    "follow_up_tasks": len(follow_up_tasks),
                    "rationale": rationale,
                },
                execution_time=0.0,
            )

        updates: dict[str, Any] = {
            "research_quality_score": quality_score,
            "supervisor_decision": decision,
            "supervisor_rationale": rationale,
            "current_stage": "supervising",
            "execution_logs": [
                {
                    "agent": "supervisor",
                    "decision": decision,
                    "quality_score": quality_score,
                    "follow_up_tasks": len(follow_up_tasks),
                }
            ],
        }
        if follow_up_tasks:
            updates["research_tasks"] = follow_up_tasks
            updates["search_queries"] = follow_up_queries
        return updates

    return supervisor_node


def route_after_supervisor(state: ResearchState) -> Literal["research", "report"]:
    """Conditional edge routing from supervisor to either research loop or report generation."""
    if (
        state.get("supervisor_decision") == "research"
        and state.get("iteration_count", 0) < state.get("maximum_iterations", 1)
        and any(t.get("status") == "pending" for t in (state.get("research_tasks") or []))
    ):
        return "research"
    return "report"
