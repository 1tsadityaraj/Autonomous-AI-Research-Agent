"""Analysis Agent node."""

import time
from typing import Any
from uuid import UUID

from app.agents.checkpointing import (
    AgentRuntimeContext,
    finish_agent_execution,
    start_agent_execution,
    update_session_status,
)
from app.agents.prompts import ANALYSIS_SYSTEM_INSTRUCTION, build_analysis_prompt
from app.agents.schemas import AnalysisAgentOutput
from app.agents.state import ResearchState
from app.db.models import ResearchFinding


def _format_source_batch(sources: list[dict[str, Any]], *, max_chars: int = 2500) -> str:
    blocks: list[str] = []
    for src in sources:
        content = (src.get("extracted_content") or src.get("snippet") or "").strip()
        if len(content) > max_chars:
            content = content[:max_chars] + "..."
        blocks.append(
            f"Source ID: {src['id']}\n"
            f"Title: {src['title']}\n"
            f"Domain: {src['domain']} | URL: {src['url']} | Content Type: {src.get('content_source', 'snippet')}\n"
            f"<source_content>\n{content}\n</source_content>"
        )
    return "\n\n---\n\n".join(blocks)


def build_analysis_node(ctx: AgentRuntimeContext):
    """Create the async analysis node bound to runtime dependencies."""

    async def analysis_node(state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        session_uuid = UUID(session_id)
        sources = list(state.get("collected_sources") or [])

        with ctx.session_factory() as db:
            update_session_status(db, session_uuid, status="analyzing")
            exec_id = start_agent_execution(
                db,
                session_id=session_uuid,
                agent_name="analyzer",
                input_data={"sources_count": len(sources)},
            )

        if not sources:
            with ctx.session_factory() as db:
                finish_agent_execution(
                    db,
                    exec_id,
                    status="completed",
                    output_data={"findings_count": 0, "note": "No sources to analyze"},
                    execution_time=0.0,
                )
            return {
                "analyzed_findings": {
                    "summary": "No web sources were available for synthesis.",
                    "topic_groups": [],
                },
                "knowledge_gaps": ["No collected sources available for research objective."],
                "current_stage": "analyzing",
                "execution_logs": [{"agent": "analyzer", "status": "completed", "findings": 0}],
            }

        started = time.perf_counter()
        batch_size = ctx.settings.agent_analysis_max_sources_per_batch
        source_by_id = {str(src["id"]): src for src in sources}
        questions = state.get("research_questions") or [state["research_query"]]

        all_findings: list[dict[str, Any]] = []
        all_topic_groups: list[dict[str, Any]] = []
        all_comparisons: list[dict[str, Any]] = []
        all_gaps: list[str] = []
        batch_summaries: list[str] = []
        total_tokens = 0

        try:
            for idx in range(0, len(sources), batch_size):
                batch = sources[idx : idx + batch_size]
                batch_ids = [str(s["id"]) for s in batch]
                prompt = build_analysis_prompt(
                    research_query=state["research_query"],
                    research_questions=questions,
                    sources_block=_format_source_batch(batch),
                    valid_source_ids=batch_ids,
                )
                llm_result = await ctx.llm_service.generate_with_system_instruction(
                    prompt,
                    ANALYSIS_SYSTEM_INSTRUCTION,
                    schema=AnalysisAgentOutput,
                )
                if llm_result.usage.total_tokens:
                    total_tokens += llm_result.usage.total_tokens

                output = llm_result.parsed
                assert isinstance(output, AnalysisAgentOutput)
                batch_summaries.append(output.batch_summary)

                for item in output.findings:
                    valid_refs = [sid for sid in item.supporting_source_ids if sid in source_by_id]
                    if not valid_refs:
                        continue
                    primary_src = source_by_id[valid_refs[0]]
                    all_findings.append(
                        {
                            "topic": item.topic,
                            "finding_text": item.finding_text,
                            "supporting_source_ids": valid_refs,
                            "primary_source_id": valid_refs[0],
                            "task_id": primary_src.get("task_id"),
                            "relevance_score": item.relevance_score,
                            "confidence_score": item.confidence_score,
                        }
                    )

                for tg in output.topic_groups:
                    tg_dict = tg.model_dump()
                    tg_dict["supporting_source_ids"] = [
                        sid for sid in tg.supporting_source_ids if sid in source_by_id
                    ]
                    all_topic_groups.append(tg_dict)

                for comp in output.comparisons_and_contradictions:
                    c_dict = comp.model_dump()
                    c_dict["source_ids"] = [sid for sid in comp.source_ids if sid in source_by_id]
                    all_comparisons.append(c_dict)

                all_gaps.extend(output.knowledge_gaps)

            with ctx.session_factory() as db:
                for f in all_findings:
                    task_uuid = UUID(f["task_id"]) if f.get("task_id") else None
                    db_finding = ResearchFinding(
                        session_id=session_uuid,
                        source_id=UUID(f["primary_source_id"]),
                        task_id=task_uuid,
                        finding_text=f["finding_text"],
                        topic=f["topic"][:200],
                        relevance_score=f["relevance_score"],
                        confidence_score=f["confidence_score"],
                    )
                    db.add(db_finding)
                    db.flush()
                    f["id"] = str(db_finding.id)
                db.commit()

                duration = round(time.perf_counter() - started, 4)
                finish_agent_execution(
                    db,
                    exec_id,
                    status="completed",
                    output_data={
                        "findings_created": len(all_findings),
                        "topic_groups_count": len(all_topic_groups),
                        "knowledge_gaps_count": len(all_gaps),
                    },
                    execution_time=duration,
                    tokens_used=total_tokens or None,
                )

            dedup_gaps = list(dict.fromkeys(g.strip() for g in all_gaps if g.strip()))
            contradictions = [c for c in all_comparisons if c.get("is_contradiction")]

            return {
                "research_findings": all_findings,
                "analyzed_findings": {
                    "summary": " ".join(batch_summaries),
                    "topic_groups": all_topic_groups,
                    "comparisons": all_comparisons,
                },
                "conflicting_information": contradictions,
                "knowledge_gaps": dedup_gaps,
                "current_stage": "analyzing",
                "execution_logs": [
                    {
                        "agent": "analyzer",
                        "status": "completed",
                        "findings_created": len(all_findings),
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

    return analysis_node
