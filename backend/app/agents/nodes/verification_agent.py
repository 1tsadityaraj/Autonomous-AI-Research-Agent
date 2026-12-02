"""Verification Agent node integrated with the VerificationService and Citation Engine."""

import time
from typing import Any
from uuid import UUID

from app.agents.checkpointing import (
    AgentRuntimeContext,
    finish_agent_execution,
    start_agent_execution,
    update_session_status,
)
from app.agents.state import ResearchState
from app.services.verification import VerificationService


def build_verification_node(ctx: AgentRuntimeContext):
    """Create the async verification node powered by VerificationService."""
    verification_service = VerificationService(ctx.llm_service)

    async def verification_node(state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        session_uuid = UUID(session_id)
        sources = list(state.get("collected_sources") or [])
        findings = list(state.get("research_findings") or [])

        with ctx.session_factory() as db:
            update_session_status(db, session_uuid, status="verifying")
            exec_id = start_agent_execution(
                db,
                session_id=session_uuid,
                agent_name="verifier",
                input_data={
                    "findings_count": len(findings),
                    "sources_count": len(sources),
                },
            )

        if not sources or not findings:
            with ctx.session_factory() as db:
                finish_agent_execution(
                    db,
                    exec_id,
                    status="completed",
                    output_data={"claims_verified": 0},
                    execution_time=0.0,
                )
            return {
                "verified_claims": [],
                "verification_metrics": {
                    "total_claims_extracted": 0,
                    "supported_claims": 0,
                    "partially_supported_claims": 0,
                    "contradicted_claims": 0,
                    "insufficient_evidence_claims": 0,
                    "unverified_claims": 0,
                    "independent_source_count": 0,
                    "citation_coverage_percentage": 0.0,
                },
                "citations": [],
                "current_stage": "verifying",
                "execution_logs": [{"agent": "verifier", "status": "completed", "claims": 0}],
            }

        started = time.perf_counter()
        try:
            with ctx.session_factory() as db:
                result = await verification_service.verify_session(
                    db,
                    session_id=session_uuid,
                    research_query=state["research_query"],
                    findings=findings,
                    sources=sources,
                )

                duration = round(time.perf_counter() - started, 4)
                metrics_dict = result.metrics.model_dump()
                finish_agent_execution(
                    db,
                    exec_id,
                    status="completed",
                    output_data=metrics_dict,
                    execution_time=duration,
                    tokens_used=result.tokens_used,
                )

            eval_by_id = {ev.source_id: ev for ev in result.source_evaluations}
            updated_sources: list[dict[str, Any]] = []
            for src in sources:
                ev = eval_by_id.get(str(src["id"]))
                if ev:
                    updated_sources.append(
                        {
                            **src,
                            "citation_number": ev.citation_number or src.get("citation_number"),
                            "credibility_status": ev.credibility_status,
                            "evaluation_notes": ev.evaluation_notes,
                            "is_accessible": ev.indicators.is_accessible,
                        }
                    )
                else:
                    updated_sources.append(src)

            existing_gaps = list(state.get("knowledge_gaps") or [])
            merged_gaps = list(dict.fromkeys([*existing_gaps, *result.research_gaps]))

            return {
                "collected_sources": updated_sources,
                "verified_claims": [c.model_dump(mode="json") for c in result.claims],
                "verification_metrics": metrics_dict,
                "citations": [c.model_dump(mode="json") for c in result.citations],
                "knowledge_gaps": merged_gaps,
                "current_stage": "verifying",
                "execution_logs": [
                    {
                        "agent": "verifier",
                        "status": "completed",
                        "claims_audited": len(result.claims),
                        "citation_coverage_percentage": result.metrics.citation_coverage_percentage,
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

    return verification_node
