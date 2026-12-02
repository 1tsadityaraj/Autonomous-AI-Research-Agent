"""Builds validated structured report documents from persisted research session data."""

from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    ResearchFinding,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    VerifiedClaim,
)
from app.services.reporting.exceptions import ReportNotFoundError
from app.services.reporting.schemas import (
    ComparativeRow,
    ConflictItem,
    ReportDocumentSchema,
    ReportFindingItem,
    TopicFindingsGroup,
)
from app.services.verification import CitationService, VerificationQualityMetrics


class ReportBuilder:
    """Assembles a structured ReportDocumentSchema from DB records without redundant LLM calls."""

    def __init__(self, citation_service: CitationService | None = None) -> None:
        self._citations = citation_service or CitationService()

    def build_from_session(
        self,
        db: Session,
        session_id: UUID,
        *,
        draft_content_override: dict[str, Any] | None = None,
        version: int | None = None,
        status: str = "draft",
    ) -> ReportDocumentSchema:
        """Load session artifacts and assemble a complete ReportDocumentSchema."""
        session_obj = db.execute(
            select(ResearchSession).where(ResearchSession.id == session_id)
        ).scalar_one_or_none()
        if session_obj is None:
            raise ReportNotFoundError(f"Research session {session_id} not found.")

        sources = list(
            db.execute(
                select(ResearchSource)
                .where(ResearchSource.session_id == session_id)
                .order_by(ResearchSource.citation_number.asc().nulls_last(), ResearchSource.created_at.asc())
            )
            .scalars()
            .all()
        )
        findings = list(
            db.execute(
                select(ResearchFinding)
                .where(ResearchFinding.session_id == session_id)
                .order_by(ResearchFinding.created_at.asc())
            )
            .scalars()
            .all()
        )
        claims = list(
            db.execute(
                select(VerifiedClaim)
                .where(VerifiedClaim.session_id == session_id, VerifiedClaim.is_latest.is_(True))
                .order_by(VerifiedClaim.created_at.asc())
            )
            .scalars()
            .all()
        )

        existing_report = db.execute(
            select(ResearchReport)
            .where(ResearchReport.session_id == session_id)
            .order_by(ResearchReport.version.desc())
            .limit(1)
        ).scalar_one_or_none()

        next_version = version or (
            int(
                db.execute(
                    select(func.coalesce(func.max(ResearchReport.version), 0)).where(
                        ResearchReport.session_id == session_id
                    )
                ).scalar_one()
            )
            + 1
        )

        # Reuse existing structured agent narrative when available
        narrative: dict[str, Any] = dict(
            draft_content_override
            or (existing_report.report_content if existing_report else {})
            or {}
        )

        source_dicts = [
            {
                "id": str(s.id),
                "citation_number": s.citation_number,
                "title": s.title,
                "publisher": s.publisher or s.domain,
                "published_date": s.published_date,
                "url": s.url,
                "domain": s.domain,
                "is_accessible": s.is_accessible,
                "evaluation_indicators": s.evaluation_indicators or {},
            }
            for s in sources
        ]
        id_to_num = self._citations.assign_citation_numbers(source_dicts)
        # Persist newly assigned citation numbers if any were missing
        for db_src, src_dict in zip(sources, source_dicts, strict=False):
            if db_src.citation_number != src_dict["citation_number"]:
                db_src.citation_number = src_dict["citation_number"]
        db.flush()

        finding_dicts = [
            {"id": str(f.id), "supporting_source_ids": [str(f.source_id)]}
            for f in findings
        ]
        claim_dicts = [
            {
                "id": str(c.id),
                "supporting_sources": c.supporting_sources,
                "contradicting_sources": c.contradicting_sources,
            }
            for c in claims
        ]
        citation_entries = self._citations.build_citations(
            sources=source_dicts,
            claims=claim_dicts,
            findings=finding_dicts,
            strict=False,
        )

        # Organize findings by topic with inline citations
        grouped_findings: dict[str, list[ReportFindingItem]] = defaultdict(list)
        for f in findings:
            sid = str(f.source_id)
            c_num = id_to_num.get(sid)
            inline = self._citations.format_inline_citations([sid], id_to_num)
            grouped_findings[f.topic].append(
                ReportFindingItem(
                    topic=f.topic,
                    finding_text=f.finding_text,
                    confidence_score=f.confidence_score,
                    citation_numbers=[c_num] if c_num else [],
                    inline_citations=inline,
                    supporting_source_ids=[sid] if sid in id_to_num else [],
                )
            )

        narrative_topics = {
            t.get("topic", ""): t for t in (narrative.get("topic_wise_analysis") or []) if isinstance(t, dict)
        }
        topic_groups: list[TopicFindingsGroup] = []
        for topic_name, topic_items in grouped_findings.items():
            t_meta = narrative_topics.get(topic_name, {})
            synthesis = (
                t_meta.get("summary")
                or f"Synthesized {len(topic_items)} evidence-linked finding(s) under {topic_name}."
            )
            topic_groups.append(
                TopicFindingsGroup(
                    topic=topic_name,
                    synthesis=synthesis,
                    findings=topic_items,
                )
            )

        # Fallback if findings exist only inside narrative draft
        if not topic_groups and narrative_topics:
            for topic_name, t_meta in narrative_topics.items():
                cited_ids = [
                    sid for sid in (t_meta.get("cited_source_ids") or []) if sid in id_to_num
                ]
                inline = self._citations.format_inline_citations(cited_ids, id_to_num)
                topic_groups.append(
                    TopicFindingsGroup(
                        topic=topic_name,
                        synthesis=t_meta.get("summary", ""),
                        findings=[
                            ReportFindingItem(
                                topic=topic_name,
                                finding_text=insight,
                                citation_numbers=[id_to_num[s] for s in cited_ids],
                                inline_citations=inline,
                                supporting_source_ids=cited_ids,
                            )
                            for insight in (t_meta.get("key_insights") or [])
                        ],
                    )
                )

        # Comparative analysis (only populated when meaningful comparisons exist)
        comparative_rows: list[ComparativeRow] = []
        for comp in narrative.get("comparison_of_findings") or []:
            if not isinstance(comp, dict):
                continue
            cited_ids = [sid for sid in (comp.get("cited_source_ids") or []) if sid in id_to_num]
            comparative_rows.append(
                ComparativeRow(
                    dimension=comp.get("dimension", "Comparison"),
                    comparison_summary=comp.get("comparison_summary", ""),
                    advantages_and_limitations=comp.get("advantages_and_limitations", ""),
                    citation_numbers=[id_to_num[s] for s in cited_ids],
                    inline_citations=self._citations.format_inline_citations(cited_ids, id_to_num),
                )
            )

        # Conflicting information derived from contradicted claims & narrative
        conflicts: list[ConflictItem] = []
        for c in claims:
            if c.verification_status == "contradicted":
                sup_nums = sorted(
                    {
                        id_to_num[str(s.get("source_id"))]
                        for s in (c.supporting_sources or [])
                        if str(s.get("source_id")) in id_to_num
                    }
                )
                con_nums = sorted(
                    {
                        id_to_num[str(s.get("source_id"))]
                        for s in (c.contradicting_sources or [])
                        if str(s.get("source_id")) in id_to_num
                    }
                )
                conflicts.append(
                    ConflictItem(
                        claim_or_topic=c.claim_text,
                        disagreement_summary=c.verification_notes
                        or "Collected sources present conflicting evidence on this claim.",
                        supporting_citations=sup_nums,
                        contradicting_citations=con_nums,
                    )
                )

        # Verification quality metrics
        total_claims = len(claims)
        traceable_claims = sum(
            1 for c in claims if (len(c.supporting_sources) + len(c.contradicting_sources)) > 0
        )
        independent_groups = {
            (s.get("evaluation_indicators") or {}).get("independent_group_key") or s["domain"]
            for s in source_dicts
            if s["is_accessible"]
            and not (s.get("evaluation_indicators") or {}).get("is_duplicate_or_syndicated", False)
        }
        metrics = VerificationQualityMetrics(
            total_claims_extracted=total_claims,
            supported_claims=sum(1 for c in claims if c.verification_status == "supported"),
            partially_supported_claims=sum(
                1 for c in claims if c.verification_status == "partially_supported"
            ),
            contradicted_claims=sum(1 for c in claims if c.verification_status == "contradicted"),
            insufficient_evidence_claims=sum(
                1 for c in claims if c.verification_status == "insufficient_evidence"
            ),
            unverified_claims=sum(1 for c in claims if c.verification_status == "unverified"),
            independent_source_count=len(independent_groups),
            citation_coverage_percentage=(
                round((traceable_claims / total_claims) * 100.0, 2) if total_claims else 0.0
            ),
        )

        claims_overview = [
            {
                "claim_text": c.claim_text,
                "verification_status": c.verification_status,
                "independent_source_count": c.independent_source_count,
                "citations": self._citations.format_inline_citations(
                    [
                        *[str(s.get("source_id")) for s in (c.supporting_sources or [])],
                        *[str(s.get("source_id")) for s in (c.contradicting_sources or [])],
                    ],
                    id_to_num,
                ),
                "verification_notes": c.verification_notes,
            }
            for c in claims
        ]

        limitations = list(
            dict.fromkeys(
                [
                    *(narrative.get("limitations") or []),
                    *(narrative.get("knowledge_gaps") or []),
                ]
            )
        )
        if not limitations:
            inaccessible_count = sum(1 for s in source_dicts if not s["is_accessible"])
            if inaccessible_count:
                limitations.append(
                    f"{inaccessible_count} discovered source(s) were inaccessible for full-text extraction."
                )
            if metrics.insufficient_evidence_claims or metrics.unverified_claims:
                limitations.append(
                    "Some claims could not be conclusively verified from the currently collected sources."
                )

        title = (
            narrative.get("research_title")
            or (existing_report.title if existing_report else None)
            or session_obj.title
        )
        exec_summary = (
            narrative.get("executive_summary")
            or (existing_report.executive_summary if existing_report else None)
            or (
                f"This report synthesizes {len(findings)} extracted finding(s) across "
                f"{len(sources)} collected source(s) and audits {total_claims} factual claim(s) "
                f"for the objective: {session_obj.research_query}"
            )
        )
        methodology = {
            "research_approach": narrative.get("research_methodology")
            or "Autonomous multi-agent planning, concurrent web search, structured synthesis, and claim verification.",
            "search_methodology": f"Targeted query decomposition executed at '{session_obj.research_depth}' depth via Tavily Search.",
            "source_collection": f"Collected {len(sources)} unique URL(s) across {len(independent_groups)} independent source group(s).",
            "verification_methodology": (
                "Claims extracted from findings were audited against source passages, flagging "
                "syndicated duplicates and distinguishing supported, partially supported, contradicted, "
                "insufficient-evidence, and unverified statements."
            ),
            "limitations": "; ".join(limitations[:2]) if limitations else "Bounded by search depth and source accessibility.",
        }
        background = narrative.get("background_and_context") or (
            f"Research Objective: {session_obj.research_query}. "
            f"This investigation covers {len(topic_groups)} primary thematic area(s)."
        )
        conclusion = narrative.get("conclusion") or (
            f"Across {total_claims} audited claims ({metrics.supported_claims} supported, "
            f"{metrics.partially_supported_claims} partially supported, "
            f"{metrics.contradicted_claims} contradicted), findings remain grounded in "
            f"{metrics.citation_coverage_percentage:.1f}% citation coverage."
        )
        key_conclusions = list(narrative.get("detailed_findings") or [])[:5]
        if not key_conclusions and findings:
            key_conclusions = [f.finding_text for f in findings[:4]]

        domain_counts = dict(Counter(s["domain"] for s in source_dicts if s["domain"]))

        return ReportDocumentSchema(
            session_id=session_obj.id,
            title=title[:300],
            research_query=session_obj.research_query,
            research_depth=session_obj.research_depth,
            version=next_version,
            status=status,
            generated_at=datetime.now(UTC),
            executive_summary=exec_summary,
            key_conclusions=key_conclusions,
            methodology=methodology,
            background_and_context=background,
            topic_groups=topic_groups,
            comparative_analysis=comparative_rows,
            conflicting_information=conflicts,
            verification_metrics=metrics,
            verified_claims_overview=claims_overview,
            limitations_and_gaps=limitations,
            conclusion=conclusion,
            references=citation_entries,
            source_domain_counts=domain_counts,
        )
