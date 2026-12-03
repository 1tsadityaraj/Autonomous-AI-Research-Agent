import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, CheckCircle2, Clock, PlusCircle, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingState } from "@/components/common/LoadingState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { EmptyState } from "@/components/common/EmptyState";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { useApp } from "@/context/AppContext";
import { getAnalyticsSummary } from "@/services/analyticsService";
import { formatDuration, formatPercent, humanizeKey } from "@/utils/formatters";

const STATUS_COLORS = {
  completed: "#10b981",
  awaiting_approval: "#f59e0b",
  planning: "#2563eb",
  researching: "#3b82f6",
  analyzing: "#6366f1",
  verifying: "#d97706",
  pending: "#64748b",
  failed: "#ef4444",
  cancelled: "#94a3b8",
};

export function AnalyticsPage() {
  const { workspaceVersion } = useApp();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await getAnalyticsSummary();
      setData(result);
    } catch (err) {
      setError(err.normalized?.message || "Failed to load research analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics, workspaceVersion]);

  if (loading) {
    return <LoadingState label="Computing live database analytics..." rows={4} />;
  }

  if (error) {
    return <ErrorBanner title="Analytics Unavailable" message={error} onRetry={loadAnalytics} />;
  }

  const kpis = data?.kpis || {};
  if (!kpis.total_sessions) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Research Analytics</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Metrics calculated directly from persisted research sessions, verification records, and
            agent telemetry.
          </p>
        </div>
        <EmptyState
          title="No analytics data recorded yet"
          description="Run your first autonomous research session to populate completion rates, citation coverage, and agent latency charts."
          action={
            <Button asChild>
              <Link to="/research/new">
                <PlusCircle className="h-4 w-4" />
                Start First Research
              </Link>
            </Button>
          }
        />
      </div>
    );
  }

  const statusData = (data.status_distribution || []).map((item) => ({
    name: humanizeKey(item.status),
    value: item.count,
    color: STATUS_COLORS[item.status] || "#2563eb",
  }));

  const credibilityData = (data.credibility_breakdown || []).map((item) => ({
    tier: humanizeKey(item.credibility_status),
    count: item.count,
  }));

  const agentData = (data.agent_performance || []).map((item) => ({
    agent: humanizeKey(item.agent_name),
    avgSeconds: item.avg_seconds,
  }));

  const timelineData = (data.activity_timeline || []).map((item) => ({
    day: item.day,
    sessions: item.sessions,
    verifiedClaims: item.verified_claims,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">Research Analytics</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Live metrics computed from persisted sessions, verified claims, sources, and agent runs.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Sessions"
          value={kpis.total_sessions}
          subtitle={`${kpis.failed_sessions} failed (${formatPercent(kpis.failure_rate, 1)})`}
          icon={Activity}
          tone="primary"
        />
        <KpiCard
          title="Completion Rate"
          value={formatPercent(kpis.completion_rate, 1)}
          subtitle={`${kpis.completed_sessions} completed session(s)`}
          icon={CheckCircle2}
          tone="success"
        />
        <KpiCard
          title="Verification Coverage"
          value={formatPercent(kpis.average_verification_coverage, 1)}
          subtitle={`${kpis.average_sources_per_session} avg sources / session`}
          icon={ShieldCheck}
          tone="indigo"
        />
        <KpiCard
          title="Avg. Agent Duration"
          value={formatDuration(kpis.average_execution_seconds)}
          subtitle="Mean stage latency"
          icon={Clock}
          tone="warning"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Research Activity Over Time</CardTitle>
            <CardDescription>Daily persisted sessions vs. verified claims audited</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {timelineData.length === 0 ? (
              <p className="text-xs text-muted-foreground">No timeline records yet.</p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={timelineData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                  <XAxis dataKey="day" fontSize={12} />
                  <YAxis fontSize={12} allowDecimals={false} />
                  <Tooltip />
                  <Line
                    type="monotone"
                    dataKey="sessions"
                    name="Sessions"
                    stroke="#2563eb"
                    strokeWidth={2}
                  />
                  <Line
                    type="monotone"
                    dataKey="verifiedClaims"
                    name="Verified Claims"
                    stroke="#10b981"
                    strokeWidth={2}
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Session Status Distribution</CardTitle>
            <CardDescription>Breakdown across workflow lifecycle states</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={statusData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={90}
                  paddingAngle={3}
                  label
                >
                  {statusData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Source Credibility Tiers</CardTitle>
            <CardDescription>Source quality distribution across collected URLs</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {credibilityData.length === 0 ? (
              <p className="text-xs text-muted-foreground">No sources collected yet.</p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={credibilityData}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                  <XAxis dataKey="tier" fontSize={12} />
                  <YAxis fontSize={12} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" name="Sources" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Agent Execution Latency (Avg Seconds)</CardTitle>
            <CardDescription>Mean runtime per LangGraph workflow node</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            {agentData.length === 0 ? (
              <p className="text-xs text-muted-foreground">No agent execution telemetry yet.</p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={agentData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                  <XAxis type="number" fontSize={12} />
                  <YAxis type="category" dataKey="agent" width={115} fontSize={12} />
                  <Tooltip />
                  <Bar dataKey="avgSeconds" name="Avg Seconds" fill="#0ea5e9" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
