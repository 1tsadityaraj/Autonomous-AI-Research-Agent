import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, Eye, FileText, History } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingState } from "@/components/common/LoadingState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { EmptyState } from "@/components/common/EmptyState";
import { PdfPreviewModal } from "@/components/reports/PdfPreviewModal";
import { useApp } from "@/context/AppContext";
import { downloadReportPdf, listReportsCatalog } from "@/services/reportService";
import { formatDateTime } from "@/utils/formatters";

export function ReportsPage() {
  const { recentSessionIds } = useApp();
  const [reports, setReports] = useState([]);
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedReport, setSelectedReport] = useState(null);

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listReportsCatalog(recentSessionIds);
      setReports(res.reports || []);
      setNotice(res.notice || "");
    } catch (err) {
      setError(err.normalized?.message || "Failed to load generated reports.");
    } finally {
      setLoading(false);
    }
  }, [recentSessionIds]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleDownload = async (report) => {
    try {
      await downloadReportPdf(
        report.id,
        report.session_id,
        `${(report.title || "research-report").toLowerCase().replace(/[^a-z0-9]+/g, "-")}-v${
          report.version
        }.pdf`
      );
    } catch (err) {
      setError(
        err.normalized?.message ||
          "Unable to download PDF. Ensure the backend ReportLab PDF file has been generated."
      );
    }
  };

  if (loading) {
    return <LoadingState label="Loading research reports catalog..." rows={3} />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">Research Reports</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Preview citation-backed PDF deliverables, inspect version history, and export reports.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" onClick={loadReports}>
          Refresh Archive
        </Button>
      </div>

      {error ? <ErrorBanner message={error} onRetry={loadReports} /> : null}
      {notice ? <ErrorBanner variant="info" title="Report Catalog Notice" message={notice} /> : null}

      {reports.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No reports generated yet"
          description="Complete or trigger PDF generation on a research session to view deliverables here."
          action={
            <Button asChild variant="outline">
              <Link to="/research/history">Browse Research Sessions</Link>
            </Button>
          }
        />
      ) : (
        <div className="grid gap-4">
          {reports.map((report) => (
            <Card key={report.id}>
              <CardContent className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={report.status} />
                    <Badge variant="outline">
                      <History className="mr-1 h-3 w-3" />v{report.version}
                    </Badge>
                    <Badge variant={report.pdf_available ? "success" : "neutral"}>
                      {report.pdf_available ? "PDF Ready" : "Metadata / Demo"}
                    </Badge>
                    <span className="text-xs text-muted-foreground">
                      Created {formatDateTime(report.created_at)}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-foreground">{report.title}</h3>
                  {report.executive_summary ? (
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {report.executive_summary}
                    </p>
                  ) : null}
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setSelectedReport(report)}
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Preview
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    disabled={!report.pdf_available}
                    onClick={() => handleDownload(report)}
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download PDF
                  </Button>
                  <Button asChild variant="ghost" size="sm">
                    <Link to={`/research/${report.session_id}`}>View Research</Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <PdfPreviewModal
        open={Boolean(selectedReport)}
        onOpenChange={(open) => !open && setSelectedReport(null)}
        report={selectedReport}
        onDownload={handleDownload}
      />
    </div>
  );
}
