"""Report Generation Agent node integrated with ReportBuilder, ReportValidator, and PDFGenerator."""

import asyncio
import time
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from app.agents.checkpointing import (
    AgentRuntimeContext,
    finish_agent_execution,
    start_agent_execution,
    update_session_status,
)
from app.agents.prompts import REPORT_SYSTEM_INSTRUCTION, build_report_prompt
from app.agents.schemas import ReportAgentOutput, ReportReferenceItem
from app.agents.state import ResearchState
from app.db.models import ResearchReport
from app.services.reporting import (
    LocalReportStorage,
    PDFGenerator,
    ReportBuilder,
    ReportValidator,
)
from app.services.verification import CitationService, format_citation_string


def build_report_node(ctx: AgentRuntimeContext):
    """Create the async report generation node producing validated draft PDFs."""
    builder = ReportBuilder()
    validator = ReportValidator()
    storage = LocalReportStorage(ctx.settings)
    pdf_generator = PDFGenerator(ctx.settings, storage=storage, validator=validator)

    async def report_node(state: ResearchState) -> dict[str, Any]:
        session_id = state["session_id"]
        session_uuid = UUID(session_id)
        sources = list(state.get("collected_sources") or [])
        findings = list(state.get("research_findings") or [])
        claims = list(state.get("verified_claims") or [])
        analyzed = state.get("analyzed_findings") or {}
        plan = state.get("research_plan") or {}
        knowledge_gaps = list(state.get("knowledge_gaps") or [])

        with ctx.session_factory() as db:
            exec_id = start_agent_execution(
                db,
                session_id=session_uuid,
                agent_name="report_writer",
                input_data={
                    "sources_count": len(sources),
                    "findings_count": len(findings),
                    "claims_count": len(claims),
                },
            )

        started = time.perf_counter()
        source_by_id = {str(src["id"]): src for src in sources}

        sources_registry_text = "\n".join(
            f"- source_id={s['id']} | title={s['title']} | url={s['url']} | domain={s['domain']}"
            for s in sources
        ) or "No sources collected."

        findings_text = "\n".join(
            f"- [{f['topic']}] {f['finding_text']} (sources={f.get('supporting_source_ids', [])})"
            for f in findings
        ) or "No findings extracted."

        claims_text = "\n".join(
            f"- [{c['verification_status'].upper()}] {c['claim_text']} ({c['verification_notes']})"
            for c in claims
        ) or "No audited claims available."

        comparisons_text = "\n".join(
            f"- {c['dimension']}: {c['comparison_notes']} (contradiction={c.get('is_contradiction', False)})"
            for c in analyzed.get("comparisons", [])
        ) or "None identified."

        try:
            prompt = build_report_prompt(
                research_query=state["research_query"],
                research_plan=plan,
                findings_text=findings_text,
                claims_text=claims_text,
                comparisons_text=comparisons_text,
                knowledge_gaps=knowledge_gaps,
                sources_registry_text=sources_registry_text,
            )
            llm_result = await ctx.llm_service.generate_with_system_instruction(
                prompt,
                REPORT_SYSTEM_INSTRUCTION,
                schema=ReportAgentOutput,
            )
            report_out = llm_result.parsed
            assert isinstance(report_out, ReportAgentOutput)

            citation_svc = CitationService()
            id_to_num = citation_svc.assign_citation_numbers(sources)

            for section in report_out.topic_wise_analysis:
                section.cited_source_ids = [
                    sid for sid in section.cited_source_ids if sid in source_by_id
                ]
            for comp in report_out.comparison_of_findings:
                comp.cited_source_ids = [
                    sid for sid in comp.cited_source_ids if sid in source_by_id
                ]

            report_out.references = [
                ReportReferenceItem(
                    source_id=str(s["id"]),
                    title=s["title"],
                    url=s["url"],
                    domain=s["domain"],
                    credibility_status=s.get("credibility_status", "unassessed"),
                )
                for s in sorted(sources, key=lambda item: id_to_num.get(str(item["id"]), 0))
            ]

            report_dict = report_out.model_dump()
            report_dict["formatted_references"] = [
                format_citation_string(
                    citation_number=id_to_num[str(s["id"])],
                    title=s["title"],
                    publisher=s.get("publisher"),
                    published_date=s.get("published_date"),
                    url=s["url"],
                )
                for s in sorted(sources, key=lambda item: id_to_num.get(str(item["id"]), 0))
            ]
            if state.get("verification_metrics"):
                report_dict["verification_metrics"] = state["verification_metrics"]

            with ctx.session_factory() as db:
                next_version = (
                    int(
                        db.execute(
                            select(func.coalesce(func.max(ResearchReport.version), 0)).where(
                                ResearchReport.session_id == session_uuid
                            )
                        ).scalar_one()
                    )
                    + 1
                )
                report_doc = builder.build_from_session(
                    db,
                    session_uuid,
                    draft_content_override=report_dict,
                    version=next_version,
                    status="awaiting_approval",
                )
                validator.validate_report_document(report_doc)
                pdf_rel_path, _, _ = await asyncio.to_thread(
                    pdf_generator.generate_and_store, report_doc
                )

                db_report = ResearchReport(
                    session_id=session_uuid,
                    title=report_doc.title,
                    executive_summary=report_doc.executive_summary,
                    report_content=report_dict,
                    pdf_path=pdf_rel_path,
                    version=next_version,
                    status="awaiting_approval",
                )
                db.add(db_report)
                db.commit()
                db.refresh(db_report)
                report_id = str(db_report.id)

                # Stop cleanly at the human approval boundary
                update_session_status(db, session_uuid, status="awaiting_approval")

                duration = round(time.perf_counter() - started, 4)
                finish_agent_execution(
                    db,
                    exec_id,
                    status="completed",
                    output_data={
                        "report_id": report_id,
                        "version": next_version,
                        "pdf_generated": True,
                    },
                    execution_time=duration,
                    tokens_used=llm_result.usage.total_tokens,
                )

            report_dict["report_id"] = report_id
            report_dict["version"] = next_version

            return {
                "final_report": report_dict,
                "approval_status": "awaiting_approval",
                "current_stage": "awaiting_approval",
                "execution_logs": [
                    {
                        "agent": "report_writer",
                        "status": "completed",
                        "report_id": report_id,
                        "pdf_generated": True,
                        "approval_status": "awaiting_approval",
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

    return report_node
