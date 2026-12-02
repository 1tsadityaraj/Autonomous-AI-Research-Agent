"""Factual claim extraction service separating compound statements into atomic claims."""

from typing import Any
from uuid import uuid4

from app.core.logging import get_logger
from app.services.llm import LLMService
from app.services.verification.schemas import ClaimExtractionLLMOutput, ClaimSchema

logger = get_logger(__name__)

_CLAIM_EXTRACTION_SYSTEM_PROMPT = """You are a Factual Claim Extraction Specialist.
Extract atomic, verifiable factual claims from the provided research findings.

Strict Rules:
1. Separate compound statements (multiple facts joined by 'and', 'while', 'whereas', etc.) into distinct atomic ClaimSchema entries.
2. Preserve exact original meaning without exaggerating or altering scope.
3. Exclude pure opinions, vague value judgments, or future speculation unless attributed as a concrete factual report.
4. Associate each claim with its exact `finding_id` and valid `source_ids` from the input.
5. NEVER invent claims not present in the provided findings."""


class ClaimExtractionService:
    """Extracts atomic factual claims from synthesized research findings via Gemini."""

    def __init__(self, llm_service: LLMService) -> None:
        self._llm = llm_service

    async def extract_claims(
        self,
        *,
        research_query: str,
        findings: list[dict[str, Any]],
        valid_source_ids: set[str],
    ) -> tuple[list[ClaimSchema], int | None]:
        """Extract atomic factual claims linked to originating findings and source IDs."""
        if not findings:
            return [], None

        finding_ids: set[str] = set()
        finding_source_map: dict[str, list[str]] = {}
        formatted_findings: list[str] = []

        for idx, f in enumerate(findings):
            fid = str(f.get("id") or f"finding-{idx + 1}")
            finding_ids.add(fid)
            raw_sids = list(f.get("supporting_source_ids") or [])
            if f.get("primary_source_id") and f["primary_source_id"] not in raw_sids:
                raw_sids.insert(0, str(f["primary_source_id"]))
            clean_sids = [str(s) for s in raw_sids if str(s) in valid_source_ids]
            finding_source_map[fid] = clean_sids
            formatted_findings.append(
                f"finding_id={fid} | topic={f.get('topic', 'General')} | "
                f"source_ids={clean_sids}\nFinding: {f.get('finding_text', '')}"
            )

        prompt = (
            f"Research Objective:\n{research_query}\n\n"
            "Research Findings:\n" + "\n\n".join(formatted_findings) + "\n\n"
            "Extract atomic factual claims, splitting compound statements while preserving meaning "
            "and original finding_id / source_ids links."
        )

        llm_result = await self._llm.generate_with_system_instruction(
            prompt,
            _CLAIM_EXTRACTION_SYSTEM_PROMPT,
            schema=ClaimExtractionLLMOutput,
        )
        parsed = llm_result.parsed
        assert isinstance(parsed, ClaimExtractionLLMOutput)

        sanitized: list[ClaimSchema] = []
        seen_texts: set[str] = set()
        for claim in parsed.claims:
            cleaned_text = claim.claim_text.strip()
            norm_key = cleaned_text.lower()
            if not cleaned_text or norm_key in seen_texts:
                continue
            seen_texts.add(norm_key)

            fid = claim.finding_id if claim.finding_id in finding_ids else None
            sids = [s for s in claim.source_ids if s in valid_source_ids]
            if not sids and fid and fid in finding_source_map:
                sids = finding_source_map[fid]

            sanitized.append(
                ClaimSchema(
                    claim_id=claim.claim_id or str(uuid4()),
                    claim_text=cleaned_text,
                    finding_id=fid,
                    source_ids=sids,
                    is_compound_split=claim.is_compound_split,
                )
            )

        logger.info("Extracted %d atomic factual claims from %d findings", len(sanitized), len(findings))
        return sanitized, llm_result.usage.total_tokens
