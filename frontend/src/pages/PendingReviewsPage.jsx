import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckSquare, ExternalLink, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingState } from "@/components/common/LoadingState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { EmptyState } from "@/components/common/EmptyState";
import { useApp } from "@/context/AppContext";
import { listPendingReviews } from "@/services/reviewService";
import { formatDateTime, truncateText } from "@/utils/formatters";

export function PendingReviewsPage() {
  const { workspaceVersion } = useApp();
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listPendingReviews();
      setReviews(res.reviews || []);
    } catch (err) {
      setError(err.normalized?.message || "Failed to load pending reviews queue.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadQueue();
  }, [loadQueue, workspaceVersion]);

  if (loading) {
    return <LoadingState label="Loading human-in-the-loop review queue..." rows={3} />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Pending Reviews</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Reports paused at the LangGraph human-approval gate awaiting sign-off or revision.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" onClick={loadQueue}>
          Refresh Queue
        </Button>
      </div>

      {error ? <ErrorBanner message={error} onRetry={loadQueue} /> : null}

      {reviews.length === 0 ? (
        <EmptyState
          icon={CheckSquare}
          title="Review queue is empty"
          description="No research sessions are currently awaiting human approval."
          action={
            <Button asChild variant="outline">
              <Link to="/research/new">Start New Research</Link>
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4">
          {reviews.map((item) => (
            <Card key={item.session_id} className="border-amber-200/80 dark:border-amber-900/50">
              <CardContent className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={item.status} />
                    {item.latest_report ? (
                      <span className="rounded bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
                        Draft v{item.latest_report.version}
                      </span>
                    ) : null}
                    <span className="text-xs text-muted-foreground">
                      Updated {formatDateTime(item.updated_at || item.created_at)}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-foreground">
                    {item.title || "Research Draft Awaiting Review"}
                  </h3>
                  <p className="text-xs text-muted-foreground">
                    {truncateText(
                      item.latest_report?.executive_summary || item.research_query,
                      180
                    )}
                  </p>
                  <div className="flex flex-wrap gap-4 text-xs text-muted-foreground">
                    <span>Sources: {item.sources_count ?? 0}</span>
                    <span>Findings: {item.findings_count ?? 0}</span>
                    <span>Verified Claims: {item.verified_claims_count ?? 0}</span>
                    {item.review_count > 0 ? (
                      <span>Prior Reviews: {item.review_count}</span>
                    ) : null}
                  </div>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Button asChild variant="outline" size="sm">
                    <Link to={`/research/${item.session_id}`}>
                      <ExternalLink className="h-3.5 w-3.5" />
                      Session Details
                    </Link>
                  </Button>
                  <Button asChild size="sm">
                    <Link to={`/reviews/${item.session_id}`}>
                      <ShieldCheck className="h-4 w-4" />
                      Open Review Decision
                    </Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
