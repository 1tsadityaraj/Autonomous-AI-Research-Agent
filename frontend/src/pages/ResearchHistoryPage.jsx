import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpDown, PlusCircle, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingState } from "@/components/common/LoadingState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { EmptyState } from "@/components/common/EmptyState";
import { useApp } from "@/context/AppContext";
import { listResearchSessions } from "@/services/researchService";
import { formatDateTime, formatPercent, truncateText } from "@/utils/formatters";

const PAGE_SIZE = 8;

const STATUS_FILTER_OPTIONS = [
  { value: "all", label: "All Statuses" },
  { value: "pending", label: "Pending" },
  { value: "planning", label: "Planning" },
  { value: "researching", label: "Researching" },
  { value: "analyzing", label: "Analyzing" },
  { value: "verifying", label: "Verifying" },
  { value: "awaiting_approval", label: "Awaiting Review" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
];

export function ResearchHistoryPage() {
  const { globalSearchQuery, workspaceVersion } = useApp();
  const [sessions, setSessions] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [searchTerm, setSearchTerm] = useState(globalSearchQuery || "");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortOrder, setSortOrder] = useState("newest");
  const [page, setPage] = useState(1);

  useEffect(() => {
    setSearchTerm(globalSearchQuery || "");
    setPage(1);
  }, [globalSearchQuery]);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listResearchSessions({
        status: statusFilter,
        search: searchTerm,
        sort: sortOrder,
        page,
        pageSize: PAGE_SIZE,
      });
      setSessions(res.sessions || []);
      setTotal(res.total || 0);
    } catch (err) {
      setError(err.normalized?.message || "Failed to load research history.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, searchTerm, sortOrder, page]);

  useEffect(() => {
    const handle = setTimeout(() => {
      loadHistory();
    }, 180);
    return () => clearTimeout(handle);
  }, [loadHistory, workspaceVersion]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Research History</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Server-side search, status filtering, and pagination across persisted research runs.
          </p>
        </div>
        <Button asChild>
          <Link to="/research/new">
            <PlusCircle className="h-4 w-4" />
            New Research
          </Link>
        </Button>
      </div>

      {error ? <ErrorBanner message={error} onRetry={loadHistory} /> : null}

      <Card>
        <CardContent className="grid grid-cols-1 gap-3 p-4 md:grid-cols-12">
          <div className="relative md:col-span-6">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              type="search"
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setPage(1);
              }}
              placeholder="Search by title or research query..."
              className="pl-9"
            />
          </div>
          <div className="md:col-span-3">
            <Select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter by status"
            >
              {STATUS_FILTER_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </Select>
          </div>
          <div className="md:col-span-3">
            <Button
              type="button"
              variant="outline"
              className="w-full justify-between"
              onClick={() => setSortOrder((prev) => (prev === "newest" ? "oldest" : "newest"))}
            >
              <span>Sort: {sortOrder === "newest" ? "Newest first" : "Oldest first"}</span>
              <ArrowUpDown className="h-4 w-4 text-muted-foreground" />
            </Button>
          </div>
        </CardContent>
      </Card>

      {loading ? (
        <LoadingState label="Querying persisted research sessions..." rows={4} />
      ) : sessions.length === 0 ? (
        <EmptyState
          title="No matching research sessions"
          description="Try clearing your search filters or launch a new autonomous research session."
          action={
            searchTerm || statusFilter !== "all" ? (
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setSearchTerm("");
                  setStatusFilter("all");
                  setPage(1);
                }}
              >
                Clear Filters
              </Button>
            ) : (
              <Button asChild>
                <Link to="/research/new">Start Research</Link>
              </Button>
            )
          }
        />
      ) : (
        <div className="space-y-3">
          {sessions.map((session) => (
            <Card key={session.session_id} className="transition-colors hover:border-primary/40">
              <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={session.status} />
                    {session.research_depth ? (
                      <span className="rounded bg-muted px-2 py-0.5 text-[11px] uppercase text-muted-foreground">
                        {session.research_depth}
                      </span>
                    ) : null}
                    <span className="text-xs text-muted-foreground">
                      Updated {formatDateTime(session.updated_at || session.created_at)}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-foreground">
                    {session.title || "Untitled Research Session"}
                  </h3>
                  <p className="text-xs text-muted-foreground">
                    {truncateText(session.research_query, 160)}
                  </p>
                  <div className="flex flex-wrap gap-4 pt-1 text-xs text-muted-foreground">
                    <span>Progress: {formatPercent(session.progress_percent)}</span>
                    <span>Sources: {session.sources_count ?? 0}</span>
                    <span>Findings: {session.findings_count ?? 0}</span>
                    <span>Claims: {session.verified_claims_count ?? 0}</span>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2">
                  {session.status === "awaiting_approval" ? (
                    <Button asChild size="sm" variant="warning">
                      <Link to={`/reviews/${session.session_id}`}>Review</Link>
                    </Button>
                  ) : null}
                  <Button asChild size="sm" variant="outline">
                    <Link to={`/research/${session.session_id}`}>Open Details</Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {totalPages > 1 ? (
        <div className="flex items-center justify-between border-t border-border pt-4 text-sm">
          <p className="text-xs text-muted-foreground">
            Showing {(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, total)} of {total}
          </p>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </Button>
            <span className="text-xs text-muted-foreground">
              Page {page} of {totalPages}
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
