"""Core VerificationService orchestrating claim extraction, evaluation, matching, corroboration, and persistence."""

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models import ResearchSource, VerifiedClaim
from app.services.llm import LLMService
from app.services.verification.citation_service import CitationService
from app.services.verification.claim_extractor import ClaimExtractionService
from app.services.verification.evidence_matcher import EvidenceMatchingService
from app.services.verification.schemas import (
    EvidenceMatchResult,
    SourceEvaluationResult,
    VerificationQualityMetrics,
    VerificationWorkflowResult,
    VerifiedClaimResult,
)
from app.services.verification.source_evaluator import SourceEvaluationService


class VerificationService:
    """End-to-end evidence-based claim verification, corroboration, and citation engine."""

    def __init__(
        self,
        llm_service: LLMService,
        *,
        claim_extractor: ClaimExtractionService | None = None,
        evidence_matcher: EvidenceMatchingService | None = None,
        source_evaluator: SourceEvaluationService | None = None,
        citation_service: CitationService | None = None,
    ) -> None:
        self._claim_extractor = claim_extractor or ClaimExtractionService(llm_service)
        self._evidence_matcher = evidence_matcher or EvidenceMatchingService(llm_service)
        self._source_evaluator = source_evaluator or SourceEvaluationService()
        self._citation_service = citation_service or CitationService()

    @staticmethod
    def calculate_metrics(
        *,
        claims: list[VerifiedClaimResult],
        source_evaluations: list[SourceEvaluationResult],
    ) -> VerificationQualityMetrics:
        """Compute measurable verification quality indicators without collapsing into a fake score."""
        total = len(claims)
        supported = sum(1 for c in claims if c.verification_status == "supported")
        partial = sum(1 for c in claims if c.verification_status == "partially_supported")
        contradicted = sum(1 for c in claims if c.verification_status == "contradicted")
        insufficient = sum(1 for c in claims if c.verification_status == "insufficient_evidence")
        unverified = sum(1 for c in claims if c.verification_status == "unverified")

        claims_with_traceable_source = sum(
            1 for c in claims if (len(c.supporting_sources) + len(c.contradicting_sources)) > 0
        )
        coverage_pct = (
            round((claims_with_traceable_source / total) * 100.0, 2) if total > 0 else 0.0
        )

        independent_groups = {
            ev.indicators.independent_group_key
            for ev in source_evaluations
            if ev.indicators.is_accessible and not ev.indicators.is_duplicate_or_syndicated
        }

        return VerificationQualityMetrics(
            total_claims_extracted=total,
            supported_claims=supported,
            partially_supported_claims=partial,
            contradicted_claims=contradicted,
            insufficient_evidence_claims=insufficient,
            unverified_claims=unverified,
            independent_source_count=len(independent_groups),
            citation_coverage_percentage=coverage_pct,
        )

    @staticmethod
    def _count_independent_supporting_sources(
        supporting_passages: list[Any],
        eval_by_source_id: dict[str, SourceEvaluationResult],
    ) -> int:
        """Count unique non-syndicated independent source groups supporting a claim."""
        groups: set[str] = set()
        for passage in supporting_passages:
            ev = eval_by_source_id.get(passage.source_id)
            if ev is None:
                continue
            if ev.indicators.is_duplicate_or_syndicated:
                # Only count the canonical/original group once, never double-counting copies
                groups.add(ev.indicators.independent_group_key)
            else:
                groups.add(ev.indicators.independent_group_key)
        return len(groups)

    def _evaluate_claim_status(
        self,
        match: EvidenceMatchResult,
        eval_by_source_id: dict[str, SourceEvaluationResult],
        id_to_citation_num: dict[str, int],
    ) -> tuple[
        Literal[
            "supported",
            "partially_supported",
            "contradicted",
            "insufficient_evidence",
            "unverified",
        ],
        float,
        int,
        str,
        list[int],
    ]:
        supporting = match.supporting_passages
        contradicting = match.contradicting_passages

        independent_count = self._count_independent_supporting_sources(
            supporting, eval_by_source_id
        )

        cited_nums = sorted(
            {
                id_to_citation_num[p.source_id]
                for p in [*supporting, *contradicting]
                if p.source_id in id_to_citation_num
            }
        )

        # Rule 1: Unverified if zero accessible sources underwent evaluation
        if match.sources_evaluated_count == 0:
            return (
                "unverified",
                0.0,
                0,
                "No accessible sources were available for evidence evaluation.",
                cited_nums,
            )

        # Rule 2: Contradicted if credible collected evidence materially conflicts
        credible_contradictions = [
            p
            for p in contradicting
            if p.is_direct_evidence or p.semantic_relevance >= 0.5
        ]
        if credible_contradictions:
            max_rel = max(p.semantic_relevance for p in credible_contradictions)
            return (
                "contradicted",
                round(max_rel, 3),
                independent_count,
                (
                    f"Contradicted by {len(credible_contradictions)} source passage(s); "
                    f"{len(supporting)} supporting passage(s) across {independent_count} independent group(s)."
                ),
                cited_nums,
            )

        # Rule 3: No supporting evidence despite evaluating accessible sources -> insufficient_evidence
        if not supporting:
            return (
                "insufficient_evidence",
                0.2,
                0,
                f"Evaluated {match.sources_evaluated_count} source(s), but none supplied direct supporting evidence.",
                cited_nums,
            )

        # Rule 4: Distinguish strong direct corroboration ('supported') vs partial/limited ('partially_supported')
        strong_direct = [
            p
            for p in supporting
            if p.is_direct_evidence and p.semantic_relevance >= 0.65
        ]
        has_primary_support = any(
            (ev := eval_by_source_id.get(p.source_id)) is not None
            and ev.indicators.primary_vs_secondary == "primary"
            for p in strong_direct
        )

        if len(strong_direct) >= 1 and (independent_count >= 2 or has_primary_support):
            avg_rel = sum(p.semantic_relevance for p in strong_direct) / len(strong_direct)
            corroboration_note = (
                f"Independently corroborated by {independent_count} distinct source group(s)."
                if independent_count >= 2
                else "Supported by direct primary source evidence; independent corroboration recommended."
            )
            return (
                "supported",
                round(avg_rel, 3),
                independent_count,
                corroboration_note,
                cited_nums,
            )

        avg_rel = sum(p.semantic_relevance for p in supporting) / len(supporting)
        return (
            "partially_supported",
            round(min(0.7, avg_rel), 3),
            independent_count,
            (
                f"Partial or single secondary source support ({independent_count} independent group(s)); "
                "additional corroboration needed for full support."
            ),
            cited_nums,
        )

    async def verify_session(
        self,
        db: Session | None,
        *,
        session_id: UUID,
        research_query: str,
        findings: list[dict[str, Any]],
        sources: list[dict[str, Any]],
    ) -> VerificationWorkflowResult:
        """Run full claim extraction, source evaluation, evidence matching, citation, and persistence."""
        now = datetime.now(UTC)
        id_to_citation_num = self._citation_service.assign_citation_numbers(sources)
        valid_source_ids = set(id_to_citation_num.keys())

        # 1. Evaluate sources transparently (accessibility, provenance, syndicated duplicates)
        source_evals = self._source_evaluator.evaluate_sources(
            sources=sources,
            research_query=research_query,
        )
        eval_by_id = {ev.source_id: ev for ev in source_evals}

        # 2. Extract atomic factual claims from findings
        total_tokens = 0
        extracted_claims, extract_tokens = await self._claim_extractor.extract_claims(
            research_query=research_query,
            findings=findings,
            valid_source_ids=valid_source_ids,
        )
        if extract_tokens:
            total_tokens += extract_tokens

        # 3. Match each claim against collected sources
        evidence_matches, match_tokens = await self._evidence_matcher.match_claims(
            claims=extracted_claims,
            sources=sources,
        )
        if match_tokens:
            total_tokens += match_tokens
        match_by_claim_id = {m.claim_id: m for m in evidence_matches}

        # 4. Verify each claim deterministically
        verified_results: list[VerifiedClaimResult] = []
        research_gaps: list[str] = []

        for claim in extracted_claims:
            match = match_by_claim_id.get(
                claim.claim_id,
                EvidenceMatchResult(claim_id=claim.claim_id, claim_text=claim.claim_text),
            )
            status, confidence, indep_count, notes, cited_nums = self._evaluate_claim_status(
                match, eval_by_id, id_to_citation_num
            )

            supporting_dicts = [
                {
                    "source_id": p.source_id,
                    "citation_number": id_to_citation_num.get(p.source_id),
                    "url": p.url,
                    "title": p.title,
                    "domain": p.domain,
                    "evidence_excerpt": p.evidence_excerpt,
                    "semantic_relevance": p.semantic_relevance,
                    "is_direct_evidence": p.is_direct_evidence,
                }
                for p in match.supporting_passages
            ]
            contradicting_dicts = [
                {
                    "source_id": p.source_id,
                    "citation_number": id_to_citation_num.get(p.source_id),
                    "url": p.url,
                    "title": p.title,
                    "domain": p.domain,
                    "evidence_excerpt": p.evidence_excerpt,
                    "semantic_relevance": p.semantic_relevance,
                    "is_direct_evidence": p.is_direct_evidence,
                }
                for p in match.contradicting_passages
            ]

            if status in {"insufficient_evidence", "unverified", "contradicted"}:
                research_gaps.append(f"[{status}] {claim.claim_text}")

            verified_results.append(
                VerifiedClaimResult(
                    claim_id=claim.claim_id,
                    finding_id=claim.finding_id,
                    claim_text=claim.claim_text,
                    verification_status=status,
                    confidence_score=confidence,
                    supporting_sources=supporting_dicts,
                    contradicting_sources=contradicting_dicts,
                    independent_source_count=indep_count,
                    citation_numbers=cited_nums,
                    verification_notes=notes,
                    evaluated_at=now,
                )
            )

        # 5. Compute measurable verification metrics & build validated citation entries
        metrics = self.calculate_metrics(
            claims=verified_results,
            source_evaluations=source_evals,
        )
        citations = self._citation_service.build_citations(
            sources=sources,
            claims=[c.model_dump() for c in verified_results],
            findings=findings,
            strict=True,
        )

        # 6. Persist source evaluations & historical claim round without deleting prior history
        if db is not None:
            self._persist_verification_results(
                db,
                session_id=session_id,
                source_evals=source_evals,
                id_to_citation_num=id_to_citation_num,
                verified_results=verified_results,
            )

        return VerificationWorkflowResult(
            claims=verified_results,
            source_evaluations=source_evals,
            metrics=metrics,
            citations=citations,
            research_gaps=research_gaps,
            tokens_used=total_tokens or None,
        )

    @staticmethod
    def _persist_verification_results(
        db: Session,
        *,
        session_id: UUID,
        source_evals: list[SourceEvaluationResult],
        id_to_citation_num: dict[str, int],
        verified_results: list[VerifiedClaimResult],
    ) -> None:
        # Update ResearchSource metadata & evaluation indicators
        db_sources = {
            str(src.id): src
            for src in db.execute(
                select(ResearchSource).where(ResearchSource.session_id == session_id)
            )
            .scalars()
            .all()
        }
        for ev in source_evals:
            db_src = db_sources.get(ev.source_id)
            if db_src is None:
                continue
            db_src.citation_number = id_to_citation_num.get(ev.source_id)
            db_src.credibility_status = ev.credibility_status
            db_src.is_accessible = ev.indicators.is_accessible
            db_src.publisher = ev.indicators.publisher
            db_src.author = ev.indicators.author
            db_src.evaluation_notes = ev.evaluation_notes
            db_src.evaluation_indicators = ev.indicators.model_dump()
            db_src.evaluated_at = ev.evaluated_at

        # Preserve prior verification history by incrementing evaluation_round and marking is_latest=False
        max_round = int(
            db.execute(
                select(func.coalesce(func.max(VerifiedClaim.evaluation_round), 0)).where(
                    VerifiedClaim.session_id == session_id
                )
            ).scalar_one()
        )
        next_round = max_round + 1

        if max_round > 0:
            db.execute(
                update(VerifiedClaim)
                .where(VerifiedClaim.session_id == session_id, VerifiedClaim.is_latest.is_(True))
                .values(is_latest=False)
            )

        for claim in verified_results:
            finding_uuid: UUID | None = None
            if claim.finding_id:
                try:
                    finding_uuid = UUID(claim.finding_id)
                except ValueError:
                    finding_uuid = None

            db_claim = VerifiedClaim(
                session_id=session_id,
                finding_id=finding_uuid,
                claim_text=claim.claim_text,
                verification_status=claim.verification_status,
                confidence_score=claim.confidence_score,
                supporting_sources=claim.supporting_sources,
                contradicting_sources=claim.contradicting_sources,
                independent_source_count=claim.independent_source_count,
                verification_notes=claim.verification_notes,
                evaluation_round=next_round,
                is_latest=True,
                evaluated_at=claim.evaluated_at,
            )
            db.add(db_claim)
            db.flush()
            claim.claim_id = str(db_claim.id)

        db.commit()
