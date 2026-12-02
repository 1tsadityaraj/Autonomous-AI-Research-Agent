"""Transparent source evaluation and duplicate/syndicated article detection."""

import re
from datetime import UTC, datetime
from typing import Any, Literal

from app.services.verification.schemas import (
    SourceEvaluationIndicators,
    SourceEvaluationResult,
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_NUMERIC_EVIDENCE_RE = re.compile(r"\b\d+(?:\.\d+)?%?\b")

_PRIMARY_DOMAINS = {
    "arxiv.org",
    "nature.com",
    "science.org",
    "ieee.org",
    "acm.org",
    "github.com",
    "docs.python.org",
    "pytorch.org",
    "tensorflow.org",
    "huggingface.co",
    "sec.gov",
    "nih.gov",
}
_VENDOR_RESEARCH_DOMAINS = {
    "openai.com",
    "anthropic.com",
    "deepmind.google",
    "blog.google",
    "ai.meta.com",
    "nvidia.com",
    "microsoft.com",
}


def _shingle_set(text: str, k: int = 5) -> set[tuple[str, ...]]:
    tokens = _TOKEN_RE.findall(text.lower())
    if len(tokens) < k:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def _jaccard_similarity(a: set[tuple[str, ...]], b: set[tuple[str, ...]]) -> float:
    if not a or not b:
        return 0.0
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def _assess_specificity(text: str) -> Literal["high", "medium", "low"]:
    if not text:
        return "low"
    numeric_hits = len(_NUMERIC_EVIDENCE_RE.findall(text))
    word_count = len(text.split())
    if word_count >= 60 and numeric_hits >= 3:
        return "high"
    if word_count >= 25 or numeric_hits >= 1:
        return "medium"
    return "low"


def _compute_relevance(text: str, query: str) -> float:
    q_tokens = {t for t in _TOKEN_RE.findall(query.lower()) if len(t) > 2}
    if not q_tokens or not text:
        return 0.0
    t_tokens = set(_TOKEN_RE.findall(text.lower()))
    overlap = len(q_tokens & t_tokens)
    return round(min(1.0, overlap / max(1, len(q_tokens))), 3)


class SourceEvaluationService:
    """Evaluates collected sources on accessibility, provenance, specificity, and duplication."""

    def evaluate_sources(
        self,
        *,
        sources: list[dict[str, Any]],
        research_query: str,
    ) -> list[SourceEvaluationResult]:
        """Evaluate every collected source transparently without blind domain trust."""
        now = datetime.now(UTC)
        results: list[SourceEvaluationResult] = []
        seen_shingles: list[tuple[str, str, set[tuple[str, ...]]]] = []

        for src in sources:
            source_id = str(src["id"])
            title = str(src.get("title") or "Untitled")
            url = str(src["url"])
            domain = str(src.get("domain") or "").lower()
            source_type = str(src.get("source_type") or "web")
            extracted = (src.get("extracted_content") or "").strip()
            snippet = (src.get("snippet") or "").strip()
            body = extracted or snippet
            is_accessible = bool(body) and src.get("is_accessible", True)
            pub_date = src.get("published_date")
            has_pub_date = pub_date is not None
            author = src.get("author") or None
            publisher = src.get("publisher") or (domain if domain else None)

            # Primary vs secondary classification (explicitly conservative; not a truth guarantee)
            if domain in _PRIMARY_DOMAINS or domain in _VENDOR_RESEARCH_DOMAINS or source_type in {
                "academic",
                "documentation",
                "government",
            }:
                origin_type: Literal["primary", "secondary", "unknown"] = "primary"
            elif body:
                origin_type = "secondary"
            else:
                origin_type = "unknown"

            # Potential conflict of interest detection (e.g. first-party vendor benchmarks/blogs)
            conflict_note: str | None = None
            if domain in _VENDOR_RESEARCH_DOMAINS or any(
                marker in url.lower() for marker in ("/press-release", "/sponsor", "/marketing")
            ):
                conflict_note = (
                    f"First-party vendor or promotional context ({domain}); independent third-party "
                    "corroboration recommended."
                )

            relevance = _compute_relevance(f"{title} {body}", research_query)
            specificity = _assess_specificity(body)

            # Duplicate / syndicated article detection via text shingling
            shingles = _shingle_set(body)
            duplicate_of: str | None = None
            is_duplicate = False
            group_key = domain or source_id

            if len(shingles) >= 4:
                for orig_id, orig_group, orig_shingles in seen_shingles:
                    if _jaccard_similarity(shingles, orig_shingles) >= 0.78:
                        is_duplicate = True
                        duplicate_of = orig_id
                        group_key = orig_group
                        break
                if not is_duplicate:
                    seen_shingles.append((source_id, group_key, shingles))
            else:
                seen_shingles.append((source_id, group_key, shingles))

            # Assign transparent evidence-quality tier (never blindly high solely by domain)
            if not is_accessible:
                credibility: Literal[
                    "high_evidence",
                    "moderate_evidence",
                    "limited_evidence",
                    "syndicated_copy",
                    "inaccessible",
                    "unassessed",
                ] = "inaccessible"
            elif is_duplicate:
                credibility = "syndicated_copy"
            elif specificity == "high" and relevance >= 0.4 and (origin_type == "primary" or has_pub_date):
                credibility = "high_evidence"
            elif relevance >= 0.25 and specificity in {"high", "medium"}:
                credibility = "moderate_evidence"
            else:
                credibility = "limited_evidence"

            notes_parts = [
                f"Origin={origin_type}",
                f"Specificity={specificity}",
                f"Relevance={relevance:.2f}",
                f"PubDate={'present' if has_pub_date else 'unavailable'}",
            ]
            if is_duplicate:
                notes_parts.append(f"Syndicated/duplicate of source {duplicate_of}")
            if conflict_note:
                notes_parts.append(conflict_note)
            if not is_accessible:
                notes_parts.append("Full source text inaccessible")

            indicators = SourceEvaluationIndicators(
                is_accessible=is_accessible,
                has_publication_date=has_pub_date,
                content_relevance=relevance,
                primary_vs_secondary=origin_type,
                author=author,
                publisher=publisher,
                evidence_specificity=specificity,
                potential_conflict_of_interest=conflict_note,
                is_duplicate_or_syndicated=is_duplicate,
                duplicate_of_source_id=duplicate_of,
                independent_group_key=group_key,
            )

            results.append(
                SourceEvaluationResult(
                    source_id=source_id,
                    citation_number=src.get("citation_number"),
                    title=title,
                    url=url,
                    domain=domain,
                    published_date=pub_date,
                    source_type=source_type,
                    credibility_status=credibility,
                    indicators=indicators,
                    evaluation_notes="; ".join(notes_parts),
                    evaluated_at=now,
                )
            )

        return results
