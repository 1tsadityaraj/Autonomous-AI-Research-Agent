"""Web Research Agent node."""

import time
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select

from app.agents.checkpointing import (
    AgentRuntimeContext,
    finish_agent_execution,
    start_agent_execution,
    update_session_status,
)
from app.agents.state import ResearchState
from app.agents.tools import execute_task_searches, extract_and_persist_sources
from app.db.base import utcnow
from app.db.models import ResearchTask
from app.services.research import NormalizedSearchResult


def build_research_node(ctx: AgentRuntimeContext):
    """Create the async web research node bound to runtime dependencies."""

    async def research_node(state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        session_uuid = UUID(session_id)
        next_iteration = state.get("iteration_count", 0) + 1
        depth = state.get("research_depth", "standard")
        tavily_depth: Literal["basic", "advanced"] = (
            "basic" if depth == "quick" else "advanced"
        )

        all_tasks = list(state.get("research_tasks") or [])
        pending_tasks = [t for t in all_tasks if t.get("status") == "pending"]
        if not pending_tasks:
            return {
                "iteration_count": next_iteration,
                "current_stage": "researching",
                "execution_logs": [
                    {
                        "agent": "web_researcher",
                        "iteration": next_iteration,
                        "status": "skipped_no_pending_tasks",
                    }
                ],
            }

        with ctx.session_factory() as db:
            update_session_status(db, session_uuid, status="researching")
            exec_id = start_agent_execution(
                db,
                session_id=session_uuid,
                agent_name="web_researcher",
                input_data={
                    "iteration": next_iteration,
                    "pending_task_ids": [t["id"] for t in pending_tasks],
                },
            )

        started = time.perf_counter()
        existing_canonical = {
            s["canonical_url"] for s in (state.get("collected_sources") or []) if "canonical_url" in s
        }

        try:
            outcomes = await execute_task_searches(
                pending_tasks,
                search_service=ctx.search_service,
                max_concurrent_searches=ctx.settings.agent_max_concurrent_searches,
                max_results_per_query=min(5, ctx.settings.tavily_max_results),
                search_depth=tavily_depth,
                existing_canonical_urls=existing_canonical,
            )

            all_new_results: list[NormalizedSearchResult] = []
            task_id_by_canonical: dict[str, str] = {}
            updated_task_records: list[dict[str, Any]] = []
            task_errors: list[dict[str, Any]] = []
            executed_queries: list[str] = []

            for outcome in outcomes:
                executed_queries.extend(outcome.queries_executed)
                updated_task_records.append(
                    {
                        "id": outcome.task_id,
                        "status": outcome.status,
                    }
                )
                for err in outcome.errors:
                    task_errors.append(
                        {
                            "agent": "web_researcher",
                            "task_id": outcome.task_id,
                            "message": err,
                        }
                    )
                for item in outcome.results:
                    all_new_results.append(item)
                    task_id_by_canonical[item.canonical_url] = outcome.task_id

            extracted_records: list[dict[str, Any]] = []
            persisted_source_dicts: list[dict[str, Any]] = []

            with ctx.session_factory() as db:
                # Update task statuses in DB
                for outcome in outcomes:
                    db_task = db.execute(
                        select(ResearchTask).where(ResearchTask.id == UUID(outcome.task_id))
                    ).scalar_one_or_none()
                    if db_task is not None:
                        db_task.status = outcome.status
                        if outcome.status == "completed":
                            db_task.completed_at = utcnow()
                db.commit()

                if all_new_results:
                    extracted_objs, persisted_objs = await extract_and_persist_sources(
                        db,
                        session_id=session_uuid,
                        search_results=all_new_results,
                        extraction_service=ctx.extraction_service,
                        source_service=ctx.source_service,
                    )
                    extracted_by_url = {e.url: e for e in extracted_objs}
                    for e in extracted_objs:
                        extracted_records.append(e.model_dump())

                    result_by_url = {r.url: r for r in all_new_results}
                    for src in persisted_objs:
                        matched_result = result_by_url.get(src.url)
                        canonical = (
                            matched_result.canonical_url if matched_result else src.url
                        )
                        ext_match = extracted_by_url.get(src.url)
                        persisted_source_dicts.append(
                            {
                                "id": str(src.id),
                                "task_id": task_id_by_canonical.get(canonical),
                                "title": src.title,
                                "url": src.url,
                                "canonical_url": canonical,
                                "domain": src.domain,
                                "snippet": src.snippet,
                                "extracted_content": src.extracted_content,
                                "content_source": (
                                    ext_match.content_source if ext_match else "snippet"
                                ),
                                "source_type": src.source_type,
                                "credibility_status": src.credibility_status,
                            }
                        )

                total_completed = sum(
                    1
                    for t in db.execute(
                        select(ResearchTask).where(ResearchTask.session_id == session_uuid)
                    )
                    .scalars()
                    .all()
                    if t.status == "completed"
                )
                update_session_status(db, session_uuid, completed_tasks=total_completed)

                duration = round(time.perf_counter() - started, 4)
                finish_agent_execution(
                    db,
                    exec_id,
                    status="completed" if (persisted_source_dicts or not task_errors) else "failed",
                    output_data={
                        "iteration": next_iteration,
                        "tasks_processed": len(outcomes),
                        "new_sources_collected": len(persisted_source_dicts),
                        "errors_count": len(task_errors),
                    },
                    execution_time=duration,
                    error_message="; ".join(e["message"] for e in task_errors)
                    if task_errors
                    else None,
                )

            # Fail only if all searches failed and the session has zero total sources
            total_sources = len(existing_canonical) + len(persisted_source_dicts)
            if total_sources == 0 and task_errors:
                raise RuntimeError(
                    f"All web research queries failed: {task_errors[0]['message']}"
                )

            return {
                "research_tasks": updated_task_records,
                "current_task": updated_task_records[-1] if updated_task_records else None,
                "search_queries": executed_queries,
                "collected_sources": persisted_source_dicts,
                "extracted_content": extracted_records,
                "iteration_count": next_iteration,
                "current_stage": "researching",
                "errors": task_errors,
                "execution_logs": [
                    {
                        "agent": "web_researcher",
                        "iteration": next_iteration,
                        "status": "completed",
                        "new_sources": len(persisted_source_dicts),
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

    return research_node
