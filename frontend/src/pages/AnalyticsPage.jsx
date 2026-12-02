import React, { useCallback, useEffect, useState } from "react";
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
import { Activity, CheckCircle2, Clock, ShieldCheck } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingState } from "@/components/common/LoadingState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { EmptyState } from "@/components/common/EmptyState";
import { KpiCard } from "@/components/dashboard/KpiCard";
import { getAnalyticsSummary } from "@/services/analyticsService";
import { formatDuration, formatPercent } from "@/utils/formatters";

export function AnalyticsPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    const result = await getAnalyticsSummary();
    setData(result);
    setLoading(false);
  }, []);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  if (loading) {
    return <LoadingState label="Loading research analytics..." rows={4} />;
  }

  if (!data || data.unavailable) {
    return (
      <EmptyState
        title="Analytics unavailable"
        description="No backend analytics summary endpoint is configured and demo fallback is disabled."
      />
    );
  }

  const { kpis, statusDistribution, activityTimeline, credibilityBreakdown, agentPerformance } = data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">Research Analytics</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Monitor verification coverage, agent execution latency, and session completion trends.
        </p>
      </div>

      {data.isSampleData ? (
        <ErrorBanner
          variant="info"
          title="Sample Analytics Data"
          message={data.notice}
        />
      ) : null}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Sessions"
          value={kpis.totalSessions}
          subtitle={data.isSampleData ? "Sample metrics" : "All time"}
          icon={Activity}
          tone="primary"
        />
        <KpiCard
          title="Success Rate"
          value={formatPercent(kpis.completionRate, 1)}
          subtitle="Completed vs. initiated"
          icon={CheckCircle2}
          tone="success"
        />
        <KpiCard
          title="Avg. Citation Coverage"
          value={formatPercent(kpis.averageVerificationCoverage, 1)}
          subtitle={`${kpis.averageSourcesPerSession} sources / session`}
          icon={ShieldCheck}
          tone="indigo"
        />
        <KpiCard
          title="Avg. Run Duration"
          value={formatDuration(kpis.averageCompletionSeconds)}
          subtitle="End-to-end draft time"
          icon={Clock}
          tone="warning"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Research Activity Over Time</CardTitle>
            <CardDescription>Daily sessions vs. verified claims audited</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={activityTimeline}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="day" fontSize={12} />
                <YAxis fontSize={12} />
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
                  data={statusDistribution}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={90}
                  paddingAngle={3}
                  label
                >
                  {statusDistribution.map((entry) => (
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
            <CardDescription>Automated trustworthiness evaluation distribution</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={credibilityBreakdown}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis dataKey="tier" fontSize={12} />
                <YAxis fontSize={12} />
                <Tooltip />
                <Bar dataKey="count" name="Sources" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Agent Stage Latency (Avg Seconds)</CardTitle>
            <CardDescription>Execution duration per LangGraph workflow node</CardDescription>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={agentPerformance} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
                <XAxis type="number" fontSize={12} />
                <YAxis type="category" dataKey="agent" width={100} fontSize={12} />
                <Tooltip />
                <Bar dataKey="avgSeconds" name="Avg Seconds" fill="#0ea5e9" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
