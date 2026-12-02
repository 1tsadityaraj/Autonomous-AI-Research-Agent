import React, { useCallback, useEffect, useMemo, useState } from "react";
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

const PAGE_SIZE = 6;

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
];

export function ResearchHistoryPage() {
  const { recentSessionIds, globalSearchQuery } = useApp();
  const [sessions, setSessions] = useState([]);
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [searchTerm, setSearchTerm] = useState(globalSearchQuery || "");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortOrder, setSortOrder] = useState("newest");
  const [page, setPage] = useState(1);

  useEffect(() => {
    if (globalSearchQuery) {
      setSearchTerm(globalSearchQuery);
      setPage(1);
    }
  }, [globalSearchQuery]);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listResearchSessions(recentSessionIds);
      setSessions(res.sessions || []);
      setNotice(res.notice || "");
    } catch (err) {
      setError(err.normalized?.message || "Failed to load research history.");
    } finally {
      setLoading(false);
    }
  }, [recentSessionIds]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const filteredSessions = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    const list = sessions.filter((item) => {
      const matchesStatus = statusFilter === "all" || item.status === statusFilter;
      const matchesQuery =
        !q ||
        (item.title || "").toLowerCase().includes(q) ||
        (item.research_query || "").toLowerCase().includes(q) ||
        (item.session_id || "").toLowerCase().includes(q);
      return matchesStatus && matchesQuery;
    });

    return [...list].sort((a, b) => {
      const timeA = new Date(a.updated_at || a.created_at || 0).getTime();
      const timeB = new Date(b.updated_at || b.created_at || 0).getTime();
      return sortOrder === "oldest" ? timeA - timeB : timeB - timeA;
    });
  }, [sessions, searchTerm, statusFilter, sortOrder]);

  const totalPages = Math.max(1, Math.ceil(filteredSessions.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginatedItems = filteredSessions.slice(
    (safePage - 1) * PAGE_SIZE,
    safePage * PAGE_SIZE
  );

  if (loading) {
    return <LoadingState label="Loading research history..." rows={4} />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Research History</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Filter, search, and inspect past and in-flight autonomous research sessions.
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
      {notice ? <ErrorBanner variant="info" title="Data Source Notice" message={notice} /> : null}

      {/* Filter bar */}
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
              placeholder="Search by title, query, or session ID..."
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

      {/* Results list */}
      {paginatedItems.length === 0 ? (
        <EmptyState
          title="No matching research sessions"
          description="Try clearing your filters or launch a new autonomous research session."
          action={
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setSearchTerm("");
                setStatusFilter("all");
              }}
            >
              Clear Filters
            </Button>
          }
        />
      ) : (
        <div className="space-y-3">
          {paginatedItems.map((session) => (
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
                    {truncateText(session.research_query || session.executive_summary, 160)}
                  </p>
                  <div className="flex flex-wrap gap-4 pt-1 text-xs text-muted-foreground">
                    <span>Progress: {formatPercent(session.progress_percent)}</span>
                    <span>Sources: {session.sources_count ?? 0}</span>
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

      {/* Pagination */}
      {totalPages > 1 ? (
        <div className="flex items-center justify-between border-t border-border pt-4 text-sm">
          <p className="text-xs text-muted-foreground">
            Showing {(safePage - 1) * PAGE_SIZE + 1}–
            {Math.min(safePage * PAGE_SIZE, filteredSessions.length)} of {filteredSessions.length}
          </p>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </Button>
            <span className="text-xs text-muted-foreground">
              Page {safePage} of {totalPages}
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={safePage >= totalPages}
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
