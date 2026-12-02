"""Research Planner Agent node."""

import time
from typing import Any
from uuid import UUID

from app.agents.checkpointing import (
    AgentRuntimeContext,
    finish_agent_execution,
    start_agent_execution,
    update_session_status,
)
from app.agents.prompts import PLANNER_SYSTEM_INSTRUCTION, build_planner_prompt
from app.agents.schemas import PlannerAgentOutput
from app.agents.state import ResearchState
from app.db.models import ResearchTask


def build_planner_node(ctx: AgentRuntimeContext):
    """Create the async planner node bound to runtime dependencies."""

    async def planner_node(state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        session_uuid = UUID(session_id)
        depth = state.get("research_depth", "standard")
        limits = ctx.settings.research_depth_limits(depth)
        max_tasks = min(state.get("maximum_tasks") or limits["max_tasks"], limits["max_tasks"])
        max_queries = min(
            state.get("maximum_queries") or limits["max_queries"], limits["max_queries"]
        )

        with ctx.session_factory() as db:
            update_session_status(db, session_uuid, status="planning")
            exec_id = start_agent_execution(
                db,
                session_id=session_uuid,
                agent_name="planner",
                input_data={
                    "research_query": state["research_query"],
                    "research_depth": depth,
                    "max_tasks": max_tasks,
                },
            )

        started = time.perf_counter()
        try:
            prompt = build_planner_prompt(
                research_query=state["research_query"],
                research_depth=depth,
                max_tasks=max_tasks,
            )
            llm_result = await ctx.llm_service.generate_with_system_instruction(
                prompt,
                PLANNER_SYSTEM_INSTRUCTION,
                schema=PlannerAgentOutput,
            )
            plan = llm_result.parsed
            assert isinstance(plan, PlannerAgentOutput)

            # Deduplicate tasks by title and enforce task/query limits
            seen_titles: set[str] = set()
            planned_tasks: list[dict[str, Any]] = []
            collected_queries: list[str] = []

            with ctx.session_factory() as db:
                for order_idx, item in enumerate(plan.tasks, start=1):
                    title_key = item.title.strip().lower()
                    if not title_key or title_key in seen_titles:
                        continue
                    if len(planned_tasks) >= max_tasks:
                        break
                    seen_titles.add(title_key)

                    task_queries = [q.strip() for q in item.search_queries if q.strip()][:3]
                    db_task = ResearchTask(
                        session_id=session_uuid,
                        title=item.title.strip(),
                        description=item.description.strip(),
                        task_order=order_idx,
                        status="pending",
                        assigned_agent=item.assigned_agent,
                    )
                    db.add(db_task)
                    db.flush()

                    planned_tasks.append(
                        {
                            "id": str(db_task.id),
                            "title": db_task.title,
                            "description": db_task.description,
                            "task_order": db_task.task_order,
                            "status": "pending",
                            "assigned_agent": db_task.assigned_agent,
                            "search_queries": task_queries,
                            "priority": item.priority,
                        }
                    )
                    collected_queries.extend(task_queries)

                db.commit()
                update_session_status(
                    db,
                    session_uuid,
                    title=plan.research_title,
                    total_tasks=len(planned_tasks),
                    completed_tasks=0,
                )

                duration = round(time.perf_counter() - started, 4)
                finish_agent_execution(
                    db,
                    exec_id,
                    status="completed",
                    output_data={
                        "research_title": plan.research_title,
                        "tasks_created": len(planned_tasks),
                        "questions_count": len(plan.research_questions),
                    },
                    execution_time=duration,
                    tokens_used=llm_result.usage.total_tokens,
                )

            return {
                "research_plan": {
                    "research_title": plan.research_title,
                    "research_objective": plan.research_objective,
                    "research_questions": plan.research_questions,
                    "subtopics": plan.subtopics,
                    "research_methodology": plan.research_methodology,
                },
                "research_questions": plan.research_questions,
                "research_tasks": planned_tasks,
                "search_queries": collected_queries[:max_queries],
                "maximum_iterations": state.get("maximum_iterations") or limits["max_iterations"],
                "maximum_tasks": max_tasks,
                "maximum_queries": max_queries,
                "iteration_count": 0,
                "current_stage": "planning",
                "execution_logs": [
                    {
                        "agent": "planner",
                        "status": "completed",
                        "tasks_created": len(planned_tasks),
                    }
                ],
            }
        except Exception as exc:
            duration = round(time.perf_counter() - started, 4)
            with ctx.session_factory() as db:
                finish_agent_execution(
                    db,
                    exec_id,
                    status="failed",
                    execution_time=duration,
                    error_message=str(exc),
                )
            raise

    return planner_node
