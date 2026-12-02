"""Stable citation numbering, inline citation formatting, and bibliography generation."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from app.services.verification.exceptions import CitationMappingError
from app.services.verification.schemas import CitationEntry


def format_citation_string(
    *,
    citation_number: int,
    title: str,
    publisher: str | None,
    published_date: datetime | None,
    url: str,
) -> str:
    """Format `[N] Source Title — Publisher — Publication Date — URL`, omitting missing metadata."""
    parts: list[str] = [f"[{citation_number}] {title.strip() or 'Untitled'}"]
    if publisher and publisher.strip():
        parts.append(publisher.strip())
    if published_date is not None:
        parts.append(published_date.strftime("%Y-%m-%d"))
    parts.append(url.strip())
    return " — ".join(parts)


class CitationService:
    """Assigns stable citation identifiers and validates claim/finding source mappings."""

    def assign_citation_numbers(self, sources: list[dict[str, Any]]) -> dict[str, int]:
        """Assign deterministic 1-based citation numbers preserving already assigned numbers."""
        assigned: dict[str, int] = {}
        used_numbers: set[int] = set()

        for src in sources:
            sid = str(src["id"])
            existing_num = src.get("citation_number")
            if isinstance(existing_num, int) and existing_num > 0 and existing_num not in used_numbers:
                assigned[sid] = existing_num
                used_numbers.add(existing_num)

        next_num = 1
        for src in sources:
            sid = str(src["id"])
            if sid in assigned:
                continue
            while next_num in used_numbers:
                next_num += 1
            assigned[sid] = next_num
            used_numbers.add(next_num)
            src["citation_number"] = next_num

        return assigned

    def format_inline_citations(
        self,
        source_ids: Sequence[str],
        source_id_to_number: dict[str, int],
        *,
        strict: bool = False,
    ) -> str:
        """Render inline bracketed citations like `[1, 3]` for valid source IDs."""
        numbers: list[int] = []
        for sid in source_ids:
            num = source_id_to_number.get(str(sid))
            if num is None:
                if strict:
                    raise CitationMappingError(
                        f"Citation references missing source record '{sid}'."
                    )
                continue
            if num not in numbers:
                numbers.append(num)
        if not numbers:
            return ""
        numbers.sort()
        return "[" + ", ".join(str(n) for n in numbers) + "]"

    def build_citations(
        self,
        *,
        sources: list[dict[str, Any]],
        claims: Sequence[dict[str, Any]] = (),
        findings: Sequence[dict[str, Any]] = (),
        strict: bool = True,
    ) -> list[CitationEntry]:
        """Build complete ordered citation entries linked to claims and findings."""
        id_to_num = self.assign_citation_numbers(sources)
        valid_ids = set(id_to_num.keys())

        claims_by_source: dict[str, list[str]] = {sid: [] for sid in valid_ids}
        for c in claims:
            cid = str(c.get("claim_id") or c.get("id") or "")
            referenced = [
                *[str(s.get("source_id")) for s in (c.get("supporting_sources") or []) if s.get("source_id")],
                *[str(s.get("source_id")) for s in (c.get("contradicting_sources") or []) if s.get("source_id")],
            ]
            for sid in referenced:
                if sid not in valid_ids:
                    if strict:
                        raise CitationMappingError(
                            f"Claim '{cid}' cites missing source record '{sid}'."
                        )
                    continue
                if cid and cid not in claims_by_source[sid]:
                    claims_by_source[sid].append(cid)

        findings_by_source: dict[str, list[str]] = {sid: [] for sid in valid_ids}
        for f in findings:
            fid = str(f.get("id") or "")
            for sid in f.get("supporting_source_ids") or []:
                s_str = str(sid)
                if s_str not in valid_ids:
                    if strict:
                        raise CitationMappingError(
                            f"Finding '{fid}' cites missing source record '{s_str}'."
                        )
                    continue
                if fid and fid not in findings_by_source[s_str]:
                    findings_by_source[s_str].append(fid)

        entries: list[CitationEntry] = []
        for src in sorted(sources, key=lambda item: id_to_num[str(item["id"])]):
            sid = str(src["id"])
            num = id_to_num[sid]
            pub_date = src.get("published_date")
            publisher = src.get("publisher")
            title = str(src.get("title") or "Untitled")
            url = str(src["url"])
            entries.append(
                CitationEntry(
                    citation_number=num,
                    source_id=UUID(sid),
                    title=title,
                    publisher=publisher,
                    published_date=pub_date,
                    url=url,
                    formatted_citation=format_citation_string(
                        citation_number=num,
                        title=title,
                        publisher=publisher,
                        published_date=pub_date,
                        url=url,
                    ),
                    linked_claim_ids=claims_by_source[sid],
                    linked_finding_ids=findings_by_source[sid],
                )
            )

        return entries
