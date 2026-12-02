"""Strongly typed shared LangGraph ResearchState and deterministic reducers."""

import operator
from typing import Annotated, Any, TypedDict


def merge_dicts_by_key(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
    *,
    key: str,
) -> list[dict[str, Any]]:
    """Merge lists of dict items deterministically by `key` without losing prior entries."""
    merged: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for item in existing or []:
        item_key = str(item.get(key, ""))
        if not item_key:
            continue
        if item_key not in merged:
            order.append(item_key)
        merged[item_key] = item
    for item in incoming or []:
        item_key = str(item.get(key, ""))
        if not item_key:
            continue
        if item_key not in merged:
            order.append(item_key)
        merged[item_key] = {**merged.get(item_key, {}), **item}
    return [merged[k] for k in order]


def merge_tasks_by_id(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Reducer merging research tasks by `id`."""
    return merge_dicts_by_key(existing, incoming, key="id")


def merge_sources_by_canonical_url(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Reducer deduplicating collected sources by `canonical_url`."""
    return merge_dicts_by_key(existing, incoming, key="canonical_url")


def merge_extracted_by_url(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Reducer deduplicating extracted source records by `url`."""
    return merge_dicts_by_key(existing, incoming, key="url")


def merge_findings_by_key(
    existing: list[dict[str, Any]],
    incoming: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Reducer accumulating unique findings by `id` or `(topic, finding_text)`."""
    merged: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for item in existing or []:
        k = str(item.get("id") or f"{item.get('topic', '')}::{item.get('finding_text', '')}")
        if k not in merged:
            order.append(k)
        merged[k] = item
    for item in incoming or []:
        k = str(item.get("id") or f"{item.get('topic', '')}::{item.get('finding_text', '')}")
        if k not in merged:
            order.append(k)
        merged[k] = {**merged.get(k, {}), **item}
    return [merged[k] for k in order]


def merge_unique_strings(existing: list[str], incoming: list[str]) -> list[str]:
    """Reducer accumulating unique strings while preserving insertion order."""
    seen: set[str] = set()
    result: list[str] = []
    for value in [*(existing or []), *(incoming or [])]:
        cleaned = value.strip()
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


class ResearchState(TypedDict, total=False):
    """Serializable LangGraph state shared across all research agents (never stores secrets)."""

    # Identity & Configuration
    session_id: str
    research_query: str
    research_depth: str

    # Planning & Tasks
    research_plan: dict[str, Any] | None
    research_questions: list[str]
    research_tasks: Annotated[list[dict[str, Any]], merge_tasks_by_id]
    current_task: dict[str, Any] | None
    search_queries: Annotated[list[str], merge_unique_strings]

    # Collected Knowledge
    collected_sources: Annotated[list[dict[str, Any]], merge_sources_by_canonical_url]
    extracted_content: Annotated[list[dict[str, Any]], merge_extracted_by_url]
    research_findings: Annotated[list[dict[str, Any]], merge_findings_by_key]

    # Analysis & Verification
    analyzed_findings: dict[str, Any] | None
    verified_claims: list[dict[str, Any]]
    verification_metrics: dict[str, Any] | None
    citations: list[dict[str, Any]]
    conflicting_information: list[dict[str, Any]]
    knowledge_gaps: list[str]

    # Supervisor Control & Limits
    research_quality_score: float
    iteration_count: int
    maximum_iterations: int
    maximum_tasks: int
    maximum_queries: int
    supervisor_decision: str
    supervisor_rationale: str

    # Progress & Observability
    current_stage: str
    execution_logs: Annotated[list[dict[str, Any]], operator.add]
    errors: Annotated[list[dict[str, Any]], operator.add]

    # Report & Human Approval Boundary
    final_report: dict[str, Any] | None
    approval_status: str
