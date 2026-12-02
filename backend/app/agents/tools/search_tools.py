"""LangGraph agent search tool wrappers reusing WebSearchService."""

import asyncio
from dataclasses import dataclass
from typing import Any, Literal

from app.core.logging import get_logger
from app.services.research import NormalizedSearchResult, WebSearchService

logger = get_logger(__name__)


@dataclass(slots=True)
class TaskSearchResult:
    """Outcome of running web searches for a single research subtask."""

    task_id: str
    status: str
    queries_executed: list[str]
    results: list[NormalizedSearchResult]
    errors: list[str]


async def execute_task_searches(
    tasks: list[dict[str, Any]],
    *,
    search_service: WebSearchService,
    max_concurrent_searches: int = 4,
    max_results_per_query: int = 5,
    search_depth: Literal["basic", "advanced"] = "advanced",
    existing_canonical_urls: set[str] | None = None,
) -> list[TaskSearchResult]:
    """Execute independent subtask searches concurrently with bounded concurrency."""
    semaphore = asyncio.Semaphore(max_concurrent_searches)
    global_seen = set(existing_canonical_urls or set())
    seen_lock = asyncio.Lock()

    async def _run_single_task(task: dict[str, Any]) -> TaskSearchResult:
        task_id = str(task["id"])
        queries = [q.strip() for q in (task.get("search_queries") or [task["title"]]) if q.strip()][:3]
        collected: list[NormalizedSearchResult] = []
        errors: list[str] = []

        for query in queries:
            async with semaphore:
                try:
                    response = await search_service.search_web(
                        query,
                        max_results=max_results_per_query,
                        search_depth=search_depth,
                    )
                except Exception as exc:
                    logger.warning("Task %s search failed for query '%s': %s", task_id, query, exc)
                    errors.append(str(exc))
                    continue

            async with seen_lock:
                for item in response.results:
                    if item.canonical_url in global_seen:
                        continue
                    global_seen.add(item.canonical_url)
                    collected.append(item)

        task_status = "failed" if (not collected and errors) else "completed"
        return TaskSearchResult(
            task_id=task_id,
            status=task_status,
            queries_executed=queries,
            results=collected,
            errors=errors,
        )

    outcomes = await asyncio.gather(*(_run_single_task(t) for t in tasks))
    return list(outcomes)
