import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  CheckSquare,
  Download,
  ExternalLink,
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
import { useToastNotification } from "@/context/ToastContext";
import { useResearchPolling } from "@/hooks/useResearchPolling";
import {
  getSessionCitations,
  getSessionExecutions,
  getSessionFindings,
  getSessionSources,
  getSessionTasks,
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
  const { preferences, bumpWorkspaceVersion } = useApp();
  const { showSuccess, showError } = useToastNotification();
  const { statusData, loading, error, lastUpdatedAt, refresh, isPollingActive } =
    useResearchPolling(sessionId, preferences.pollingIntervalMs);

  const [tasks, setTasks] = useState([]);
  const [findings, setFindings] = useState([]);
  const [executions, setExecutions] = useState([]);
  const [sourcesData, setSourcesData] = useState({ total_sources: 0, sources: [] });
  const [verificationData, setVerificationData] = useState(null);
  const [citationsData, setCitationsData] = useState({ total_citations: 0, citations: [] });
  const [reportsHistory, setReportsHistory] = useState([]);
  const [supportingError, setSupportingError] = useState(null);
  const [generatingPdf, setGeneratingPdf] = useState(false);

  const loadSupportingData = useCallback(async () => {
    if (!sessionId) return;
    setSupportingError(null);
    try {
      const [tasksRes, findingsRes, execsRes, sourcesRes, verRes, citRes, repRes] =
        await Promise.all([
          getSessionTasks(sessionId),
          getSessionFindings(sessionId),
          getSessionExecutions(sessionId),
          getSessionSources(sessionId),
          getSessionVerification(sessionId),
          getSessionCitations(sessionId),
          getSessionReportHistory(sessionId),
        ]);
      setTasks(tasksRes.tasks || []);
      setFindings(findingsRes.findings || []);
      setExecutions(execsRes.executions || []);
      setSourcesData(sourcesRes);
      setVerificationData(verRes);
      setCitationsData(citRes);
      setReportsHistory(repRes.reports || []);
    } catch (err) {
      // Only show banner if session exists; missing session is already handled by statusData error
      if (err.normalized?.status !== 404) {
        setSupportingError(err.normalized?.message || "Failed to refresh session artifacts.");
      }
    }
  }, [sessionId]);

  useEffect(() => {
    if (statusData) {
      loadSupportingData();
    }
  }, [
    loadSupportingData,
    statusData?.status,
    statusData?.completed_tasks,
    statusData?.sources_count,
    statusData?.findings_count,
    statusData?.verified_claims_count,
    statusData?.has_draft_report,
  ]);

  const handleGeneratePdf = async () => {
    if (generatingPdf) return;
    setGeneratingPdf(true);
    try {
      const report = await generateSessionReport(sessionId);
      bumpWorkspaceVersion();
      showSuccess(
        `Report v${report.version} Generated`,
        "PDF compiled and persisted cleanly on the backend."
      );
      await Promise.all([refresh(), loadSupportingData()]);
    } catch (err) {
      showError(
        "Report Generation Failed",
        err.normalized?.message || "Unable to generate PDF report."
      );
    } finally {
      setGeneratingPdf(false);
    }
  };

  const handleDownloadLatest = async (report) => {
    try {
      const filename = await downloadReportPdf(
        report.id,
        sessionId,
        `research-report-${sessionId}-v${report.version}.pdf`
      );
      showSuccess("Download Started", `Saved ${filename}`);
    } catch (err) {
      showError(
        "Download Failed",
        err.normalized?.message || "PDF file is not available for download."
      );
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
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <StatusBadge status={statusData?.status} />
            {isPollingActive ? (
              <span className="text-xs text-primary">
                Live polling active ({Math.round(preferences.pollingIntervalMs / 1000)}s)
              </span>
            ) : null}
            {statusData?.started_at ? (
              <span className="text-xs text-muted-foreground">
                Started {formatDateTime(statusData.started_at)}
              </span>
            ) : null}
            {statusData?.completed_at ? (
              <span className="text-xs text-muted-foreground">
                • Finished {formatDateTime(statusData.completed_at)}
              </span>
            ) : null}
            {lastUpdatedAt ? (
              <span className="text-xs text-muted-foreground">
                • Synced {formatDateTime(lastUpdatedAt)}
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
            disabled={generatingPdf}
            onClick={handleGeneratePdf}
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
      {supportingError ? (
        <ErrorBanner
          title="Partial artifact sync error"
          message={supportingError}
          onRetry={loadSupportingData}
        />
      ) : null}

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

      <Tabs defaultValue="overview" className="w-full">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="activity">Agent Activity ({tasks.length})</TabsTrigger>
          <TabsTrigger value="sources">Sources ({sourcesData.sources?.length || 0})</TabsTrigger>
          <TabsTrigger value="findings">Findings ({findings.length})</TabsTrigger>
          <TabsTrigger value="verification">
            Verified Claims ({verificationData?.claims?.length || 0})
          </TabsTrigger>
          <TabsTrigger value="logs">Logs ({executions.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Session Summary & Citations</CardTitle>
              <CardDescription>
                Approval Status: {statusData?.approval_status || "pending"} • Report Status:{" "}
                {statusData?.latest_report_status || "not generated"}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              {statusData?.research_query ? (
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Research Objective
                  </p>
                  <p className="mt-1 leading-relaxed text-foreground">{statusData.research_query}</p>
                </div>
              ) : null}
              {statusData?.executive_summary ? (
                <div className="rounded-xl border border-border bg-muted/40 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Executive Summary (Report v{statusData.latest_report_version || 1})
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
                      <li
                        key={cit.source_id}
                        className="flex items-start justify-between gap-3 rounded-lg border border-border px-3 py-2"
                      >
                        <div>
                          <span className="font-semibold text-foreground">
                            [{cit.citation_number}]{" "}
                          </span>
                          {cit.formatted_citation || cit.title}
                        </div>
                        {cit.url ? (
                          <a
                            href={cit.url}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="inline-flex shrink-0 items-center gap-1 text-primary hover:underline"
                          >
                            Link
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="flex items-center gap-2 text-xs text-muted-foreground">
                  <FileText className="h-4 w-4" />
                  Formatted citations will appear once the verification engine runs.
                </p>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="activity">
          <AgentActivityTab tasks={tasks} />
        </TabsContent>

        <TabsContent value="sources">
          <SourcesTab sources={sourcesData.sources || []} />
        </TabsContent>

        <TabsContent value="findings">
          <FindingsTab findings={findings} />
        </TabsContent>

        <TabsContent value="verification">
          <VerificationTab verification={verificationData} />
        </TabsContent>

        <TabsContent value="logs">
          <LogsTab executions={executions} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
