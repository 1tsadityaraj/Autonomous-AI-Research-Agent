import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Clock,
  FileText,
  FolderKanban,
  PlusCircle,
  ShieldCheck,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { StatusBadge } from "@/components/common/StatusBadge";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { LoadingState } from "@/components/common/LoadingState";
import { EmptyState } from "@/components/common/EmptyState";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { useApp } from "@/context/AppContext";
import { listResearchSessions } from "@/services/researchService";
import { formatPercent, formatRelativeTime, truncateText } from "@/utils/formatters";

export function DashboardPage() {
  const { backendStatus, workspaceVersion, refreshHealth } = useApp();
  const [sessions, setSessions] = useState([]);
  const [summary, setSummary] = useState({
    total_sessions: 0,
    active_sessions: 0,
    awaiting_approval_sessions: 0,
    completed_sessions: 0,
    failed_sessions: 0,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await listResearchSessions({ page: 1, pageSize: 5, sort: "newest" });
      setSessions(result.sessions || []);
      if (result.summary) {
        setSummary(result.summary);
      }
    } catch (err) {
      setError(err.normalized?.message || "Failed to load workspace dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard, workspaceVersion]);

  if (loading) {
    return <LoadingState label="Loading autonomous research workspace..." rows={4} />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Research Workspace</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Launch, monitor, verify, and review autonomous multi-agent research reports.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <Button asChild variant="outline">
            <Link to="/reviews">Review Queue ({summary.awaiting_approval_sessions})</Link>
          </Button>
          <Button asChild>
            <Link to="/research/new">
              <PlusCircle className="h-4 w-4" />
              New Research
            </Link>
          </Button>
        </div>
      </div>

      {error ? (
        <ErrorBanner
          title="Unable to load live research sessions"
          message={error}
          onRetry={() => {
            refreshHealth();
            loadDashboard();
          }}
        />
      ) : null}

      {/* Real KPI Cards from PostgreSQL / SQLAlchemy */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Sessions"
          value={summary.total_sessions}
          subtitle="Persisted research projects"
          icon={FolderKanban}
          tone="primary"
        />
        <KpiCard
          title="Active Workflows"
          value={summary.active_sessions}
          subtitle="Planning, searching, or verifying"
          icon={Activity}
          tone="indigo"
        />
        <KpiCard
          title="Pending Approvals"
          value={summary.awaiting_approval_sessions}
          subtitle="Drafts paused at human review gate"
          icon={Clock}
          tone="warning"
        />
        <KpiCard
          title="Completed Reports"
          value={summary.completed_sessions}
          subtitle="Approved & finalized deliverables"
          icon={CheckCircle2}
          tone="success"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Recent sessions */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4">
            <div>
              <CardTitle>Recent Research Sessions</CardTitle>
              <CardDescription>
                Live execution progress, sources, and verified claim counts
              </CardDescription>
            </div>
            <Button asChild variant="ghost" size="sm">
              <Link to="/research/history">
                View all
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
            {sessions.length === 0 ? (
              <EmptyState
                title="No research sessions yet"
                description="Start your first autonomous multi-agent research run to populate this workspace."
                action={
                  <Button asChild>
                    <Link to="/research/new">Launch Research</Link>
                  </Button>
                }
              />
            ) : (
              sessions.map((session) => (
                <Link
                  key={session.session_id}
                  to={`/research/${session.session_id}`}
                  className="block rounded-xl border border-border bg-background/70 p-4 transition-colors hover:border-primary/40 hover:bg-accent/40"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <h3 className="truncate text-sm font-semibold text-foreground">
                        {session.title || "Untitled Research Session"}
                      </h3>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {truncateText(session.research_query, 110)}
                      </p>
                    </div>
                    <StatusBadge status={session.status} />
                  </div>

                  <div className="mt-3 space-y-1.5">
                    <div className="flex items-center justify-between text-xs text-muted-foreground">
                      <span>
                        Stage:{" "}
                        <strong className="text-foreground">
                          {session.current_stage || session.status}
                        </strong>
                      </span>
                      <span>{formatPercent(session.progress_percent)}</span>
                    </div>
                    <Progress value={session.progress_percent} />
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                    <span>{session.sources_count ?? 0} sources</span>
                    <span>{session.findings_count ?? 0} findings</span>
                    <span>{session.verified_claims_count ?? 0} claims verified</span>
                    <span className="ml-auto">
                      {formatRelativeTime(session.updated_at || session.created_at)}
                    </span>
                  </div>
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        {/* System Health + Quick Actions */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>System Health</CardTitle>
              <CardDescription>Live API & PostgreSQL connectivity status</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex items-center justify-between rounded-lg border border-border px-3 py-2.5">
                <span className="text-muted-foreground">FastAPI Backend</span>
                <span
                  className={`font-medium ${
                    backendStatus.reachable
                      ? "text-emerald-600 dark:text-emerald-400"
                      : "text-rose-600 dark:text-rose-400"
                  }`}
                >
                  {backendStatus.reachable ? "Healthy" : "Offline"}
                </span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-border px-3 py-2.5">
                <span className="text-muted-foreground">Database Engine</span>
                <span
                  className={`font-medium ${
                    backendStatus.databaseConnected
                      ? "text-emerald-600 dark:text-emerald-400"
                      : "text-amber-600 dark:text-amber-400"
                  }`}
                >
                  {backendStatus.databaseConnected ? "Connected" : "Unavailable"}
                </span>
              </div>
              <div className="rounded-lg bg-muted/50 p-3 text-xs text-muted-foreground">
                Orchestration stack: LangGraph multi-agent planner, Gemini synthesis, Tavily web
                search, and ReportLab PDF engine.
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Quick Actions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <Button asChild variant="outline" className="w-full justify-start">
                <Link to="/research/new">
                  <PlusCircle className="h-4 w-4 text-primary" />
                  Start New Autonomous Research
                </Link>
              </Button>
              <Button asChild variant="outline" className="w-full justify-start">
                <Link to="/reviews">
                  <ShieldCheck className="h-4 w-4 text-amber-500" />
                  Inspect Pending Human Reviews
                </Link>
              </Button>
              <Button asChild variant="outline" className="w-full justify-start">
                <Link to="/reports">
                  <FileText className="h-4 w-4 text-emerald-500" />
                  Browse PDF Reports Archive
                </Link>
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
