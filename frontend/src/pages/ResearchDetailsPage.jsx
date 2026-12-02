import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  CheckSquare,
  Download,
  FileText,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingState } from "@/components/common/LoadingState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { WorkflowTracker } from "@/components/research/WorkflowTracker";
import { AgentActivityTab } from "@/components/research/AgentActivityTab";
import { SourcesTab } from "@/components/research/SourcesTab";
import { FindingsTab } from "@/components/research/FindingsTab";
import { VerificationTab } from "@/components/research/VerificationTab";
import { LogsTab } from "@/components/research/LogsTab";
import { useApp } from "@/context/AppContext";
import { useResearchPolling } from "@/hooks/useResearchPolling";
import {
  getSessionCitations,
  getSessionSources,
  getSessionSupplementaryDetails,
  getSessionVerification,
} from "@/services/researchService";
import {
  downloadReportPdf,
  generateSessionReport,
  getSessionReportHistory,
} from "@/services/reportService";
import { formatDateTime, formatPercent } from "@/utils/formatters";

export function ResearchDetailsPage() {
  const { sessionId } = useParams();
  const { preferences } = useApp();
  const { statusData, isDemoData, loading, error, lastUpdatedAt, refresh, isPollingActive } =
    useResearchPolling(sessionId, preferences.pollingIntervalMs);

  const [sourcesData, setSourcesData] = useState({ total_sources: 0, sources: [] });
  const [verificationData, setVerificationData] = useState(null);
  const [citationsData, setCitationsData] = useState({ total_citations: 0, citations: [] });
  const [reportsHistory, setReportsHistory] = useState([]);
  const [actionMessage, setActionMessage] = useState(null);
  const [generatingPdf, setGeneratingPdf] = useState(false);

  const loadSupportingData = useCallback(async () => {
    if (!sessionId) return;
    const [sources, verification, citations] = await Promise.all([
      getSessionSources(sessionId),
      getSessionVerification(sessionId),
      getSessionCitations(sessionId),
    ]);
    setSourcesData(sources);
    setVerificationData(verification);
    setCitationsData(citations);

    try {
      const history = await getSessionReportHistory(sessionId);
      setReportsHistory(history.reports || []);
    } catch {
      setReportsHistory([]);
    }
  }, [sessionId]);

  useEffect(() => {
    loadSupportingData();
  }, [loadSupportingData, statusData?.status]);

  const supplementary = getSessionSupplementaryDetails(sessionId, isDemoData);

  const handleGeneratePdf = async () => {
    setGeneratingPdf(true);
    setActionMessage(null);
    try {
      const report = await generateSessionReport(sessionId);
      setActionMessage({
        variant: "info",
        title: `PDF Report v${report.version} Generated`,
        message: "Report stored on backend and ready for preview or download.",
      });
      await loadSupportingData();
    } catch (err) {
      setActionMessage({
        variant: "error",
        title: "Report generation failed",
        message: err.normalized?.message || "Ensure backend PostgreSQL and ReportLab are available.",
      });
    } finally {
      setGeneratingPdf(false);
    }
  };

  const handleDownloadLatest = async (report) => {
    try {
      await downloadReportPdf(report.id, sessionId, `research-report-v${report.version}.pdf`);
    } catch (err) {
      setActionMessage({
        variant: "error",
        title: "Download unavailable",
        message: err.normalized?.message || "PDF file is not available for download yet.",
      });
    }
  };

  if (loading && !statusData) {
    return <LoadingState label="Loading research session details..." rows={4} />;
  }

  if (error && !statusData) {
    return (
      <div className="space-y-4">
        <ErrorBanner title="Failed to load research session" message={error} onRetry={refresh} />
        <Button asChild variant="outline">
          <Link to="/research/history">Back to Research History</Link>
        </Button>
      </div>
    );
  }

  const latestReport = reportsHistory[0];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <StatusBadge status={statusData?.status} />
            {isDemoData ? (
              <span className="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700 dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-300">
                Sample Demo Session
              </span>
            ) : isPollingActive ? (
              <span className="text-xs text-muted-foreground">
                Live polling active ({Math.round(preferences.pollingIntervalMs / 1000)}s)
              </span>
            ) : null}
            {lastUpdatedAt ? (
              <span className="text-xs text-muted-foreground">
                Updated {formatDateTime(lastUpdatedAt)}
              </span>
            ) : null}
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            {statusData?.title || "Autonomous Research Session"}
          </h1>
          <p className="font-mono text-xs text-muted-foreground">Session ID: {sessionId}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              refresh();
              loadSupportingData();
            }}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
          {statusData?.status === "awaiting_approval" ? (
            <Button asChild size="sm" variant="warning">
              <Link to={`/reviews/${sessionId}`}>
                <CheckSquare className="h-4 w-4" />
                Review Draft
              </Link>
            </Button>
          ) : null}
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={generatingPdf || isDemoData}
            onClick={handleGeneratePdf}
            title={isDemoData ? "Available when connected to live backend" : undefined}
          >
            <Sparkles className="h-3.5 w-3.5" />
            {generatingPdf ? "Generating PDF..." : "Generate PDF"}
          </Button>
          {latestReport?.pdf_available ? (
            <Button type="button" size="sm" onClick={() => handleDownloadLatest(latestReport)}>
              <Download className="h-3.5 w-3.5" />
              Download v{latestReport.version}
            </Button>
          ) : null}
        </div>
      </div>

      {statusData?.error_message ? (
        <ErrorBanner title="Workflow Error Reported" message={statusData.error_message} />
      ) : null}
      {actionMessage ? (
        <ErrorBanner
          variant={actionMessage.variant}
          title={actionMessage.title}
          message={actionMessage.message}
        />
      ) : null}

      {/* Progress & Stage Tracker */}
      <WorkflowTracker status={statusData?.status} currentStage={statusData?.current_stage} />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-muted-foreground">Overall Progress</p>
            <p className="mt-1 text-xl font-bold">{formatPercent(statusData?.progress_percent)}</p>
            <Progress value={statusData?.progress_percent} className="mt-2" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-muted-foreground">Agent Tasks</p>
            <p className="mt-1 text-xl font-bold">
              {statusData?.completed_tasks ?? 0} / {statusData?.total_tasks ?? 0}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-muted-foreground">Sources Collected</p>
            <p className="mt-1 text-xl font-bold">
              {sourcesData.total_sources || statusData?.sources_count || 0}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-muted-foreground">Findings Synthesized</p>
            <p className="mt-1 text-xl font-bold">{statusData?.findings_count ?? 0}</p>
          </CardContent>
        </Card>
        <Card className="col-span-2 lg:col-span-1">
          <CardContent className="p-4">
            <p className="text-xs text-muted-foreground">Verified Claims</p>
            <p className="mt-1 text-xl font-bold">
              {verificationData?.summary?.total_claims_extracted ??
                statusData?.verified_claims_count ??
                0}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Detailed Tabs */}
      <Tabs defaultValue="overview" className="w-full">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="activity">Agent Activity</TabsTrigger>
          <TabsTrigger value="sources">
            Sources ({sourcesData.sources?.length || 0})
          </TabsTrigger>
          <TabsTrigger value="findings">Findings</TabsTrigger>
          <TabsTrigger value="verification">
            Verified Claims ({verificationData?.claims?.length || 0})
          </TabsTrigger>
          <TabsTrigger value="logs">Logs</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Session Summary & Citations</CardTitle>
              <CardDescription>
                Approval Status: {statusData?.approval_status || "not_ready"} • Draft Report:{" "}
                {statusData?.has_draft_report ? "Available" : "Pending"}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              {statusData?.research_query ? (
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Original Research Prompt
                  </p>
                  <p className="mt-1 leading-relaxed text-foreground">{statusData.research_query}</p>
                </div>
              ) : null}
              {statusData?.executive_summary ? (
                <div className="rounded-xl border border-border bg-muted/40 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Executive Summary Preview
                  </p>
                  <p className="mt-1 leading-relaxed text-foreground">
                    {statusData.executive_summary}
                  </p>
                </div>
              ) : null}

              {citationsData.citations?.length > 0 ? (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Formatted Citations ({citationsData.total_citations})
                  </p>
                  <ul className="space-y-2 text-xs text-muted-foreground">
                    {citationsData.citations.map((cit) => (
                      <li key={cit.source_id} className="rounded-lg border border-border px-3 py-2">
                        <span className="font-semibold text-foreground">
                          [{cit.citation_number}]{" "}
                        </span>
                        {cit.formatted_citation || cit.title}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="flex items-center gap-2 text-xs text-muted-foreground">
                  <FileText className="h-4 w-4" />
                  Formatted citations populate once the Citation Engine links verified claims.
                </p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="activity">
          <AgentActivityTab
            tasks={supplementary.tasks}
            totalTasksCount={statusData?.total_tasks || 0}
            completedTasksCount={statusData?.completed_tasks || 0}
            isDemoData={isDemoData}
          />
        </TabsContent>

        <TabsContent value="sources">
          <SourcesTab sources={sourcesData.sources || []} />
        </TabsContent>

        <TabsContent value="findings">
          <FindingsTab
            findings={supplementary.findings}
            findingsCount={statusData?.findings_count || 0}
            isDemoData={isDemoData}
          />
        </TabsContent>

        <TabsContent value="verification">
          <VerificationTab verification={verificationData} />
        </TabsContent>

        <TabsContent value="logs">
          <LogsTab logs={supplementary.logs} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
