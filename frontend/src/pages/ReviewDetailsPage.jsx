import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  Eye,
  History,
  RotateCcw,
  XCircle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingState } from "@/components/common/LoadingState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { VerificationTab } from "@/components/research/VerificationTab";
import { SourcesTab } from "@/components/research/SourcesTab";
import { PdfPreviewModal } from "@/components/reports/PdfPreviewModal";
import { useApp } from "@/context/AppContext";
import { useToastNotification } from "@/context/ToastContext";
import { getSessionSources, getSessionVerification } from "@/services/researchService";
import { downloadReportPdf } from "@/services/reportService";
import {
  approveReport,
  getReviewDetail,
  rejectReport,
  requestRevision,
} from "@/services/reviewService";
import { formatDateTime } from "@/utils/formatters";

const DECISION_META = {
  approve: {
    title: "Approve Research Report",
    description:
      "Confirm that verified claims, citations, and executive findings meet quality standards to mark the session completed.",
    confirmLabel: "Confirm Approval",
    confirmVariant: "success",
    requiresComment: false,
  },
  request_revision: {
    title: "Request Agent Revision",
    description:
      "Return the research session to the multi-agent workflow with specific reviewer instructions.",
    confirmLabel: "Send Revision Request",
    confirmVariant: "warning",
    requiresComment: true,
  },
  reject: {
    title: "Reject Research Draft",
    description:
      "Reject this draft report and record mandatory justification in the HumanReview audit trail.",
    confirmLabel: "Confirm Rejection",
    confirmVariant: "destructive",
    requiresComment: true,
  },
};

export function ReviewDetailsPage() {
  const { reviewId } = useParams();
  const { bumpWorkspaceVersion } = useApp();
  const { showSuccess, showError } = useToastNotification();

  const [detail, setDetail] = useState(null);
  const [verification, setVerification] = useState(null);
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState("");
  const [activeDecision, setActiveDecision] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);

  const loadReviewContext = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [revRes, verRes, srcRes] = await Promise.all([
        getReviewDetail(reviewId),
        getSessionVerification(reviewId),
        getSessionSources(reviewId),
      ]);
      setDetail(revRes);
      setVerification(verRes);
      setSources(srcRes.sources || []);
    } catch (err) {
      setError(err.normalized?.message || "Failed to load review details.");
    } finally {
      setLoading(false);
    }
  }, [reviewId]);

  useEffect(() => {
    loadReviewContext();
  }, [loadReviewContext]);

  const isReviewable =
    detail?.session_status === "awaiting_approval" && Boolean(detail?.latest_report);

  const openDecisionDialog = (decision) => {
    setCommentError("");
    const meta = DECISION_META[decision];
    if (meta.requiresComment && comment.trim().length < 5) {
      setCommentError(
        "Reviewer comments of at least 5 characters are required when requesting a revision or rejecting."
      );
      return;
    }
    setActiveDecision(decision);
  };

  const handleConfirmDecision = async () => {
    if (!activeDecision || submitting) return;
    const meta = DECISION_META[activeDecision];
    if (meta.requiresComment && comment.trim().length < 5) {
      setCommentError("Please provide at least 5 characters of review feedback.");
      return;
    }

    setSubmitting(true);
    try {
      let actionResult;
      if (activeDecision === "approve") {
        actionResult = await approveReport(reviewId, comment);
      } else if (activeDecision === "request_revision") {
        actionResult = await requestRevision(reviewId, comment, true);
      } else {
        actionResult = await rejectReport(reviewId, comment);
      }

      setActiveDecision(null);
      setComment("");
      bumpWorkspaceVersion();
      showSuccess("Review Decision Saved", actionResult.message);
      await loadReviewContext();
    } catch (err) {
      setActiveDecision(null);
      showError(
        "Review Action Failed",
        err.normalized?.message || "Unable to submit review decision."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleDownloadPdf = async (report) => {
    try {
      const filename = await downloadReportPdf(
        report.id,
        reviewId,
        `research-report-${reviewId}-v${report.version}.pdf`
      );
      showSuccess("Download Started", `Saved ${filename}`);
    } catch (err) {
      showError(
        "PDF Download Failed",
        err.normalized?.message || "PDF could not be downloaded."
      );
    }
  };

  if (loading) {
    return <LoadingState label="Loading draft report and verification evidence..." rows={4} />;
  }

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <ErrorBanner title="Review session unavailable" message={error} onRetry={loadReviewContext} />
        <Button asChild variant="outline">
          <Link to="/reviews">Back to Pending Reviews</Link>
        </Button>
      </div>
    );
  }

  const dialogMeta = activeDecision ? DECISION_META[activeDecision] : null;
  const latestReport = detail.latest_report;
  const reviewHistory = detail.review_history || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <Link
            to="/reviews"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Review Queue
          </Link>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-foreground">{detail.title}</h1>
            <StatusBadge status={detail.session_status} />
          </div>
          <p className="font-mono text-xs text-muted-foreground">Session ID: {reviewId}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {latestReport?.pdf_available ? (
            <>
              <Button type="button" variant="outline" size="sm" onClick={() => setPreviewOpen(true)}>
                <Eye className="h-3.5 w-3.5" />
                Preview PDF
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => handleDownloadPdf(latestReport)}
              >
                <Download className="h-3.5 w-3.5" />
                Download v{latestReport.version}
              </Button>
            </>
          ) : null}
          <Button asChild variant="outline" size="sm">
            <Link to={`/research/${reviewId}`}>Inspect Workflow</Link>
          </Button>
        </div>
      </div>

      {!isReviewable ? (
        <ErrorBanner
          variant="info"
          title={`Review Actions Locked (Current status: ${detail.session_status})`}
          message={
            latestReport
              ? "Review decisions are only permitted while the session status is 'awaiting_approval'."
              : "No draft report exists yet for this session."
          }
        />
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>Draft Executive Summary</CardTitle>
              <CardDescription>
                {latestReport
                  ? `Draft Report v${latestReport.version} • Status: ${latestReport.status} • Sources: ${detail.sources_count}`
                  : "No draft report attached yet"}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm leading-relaxed text-muted-foreground">
              {latestReport?.executive_summary ? (
                <p className="text-foreground">{latestReport.executive_summary}</p>
              ) : (
                <p>No executive summary available yet.</p>
              )}
              <div className="rounded-lg bg-muted/50 p-3 text-xs">
                <span className="font-semibold text-foreground">Research Objective: </span>
                {detail.research_query}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Verification & Conflict Audit</CardTitle>
              <CardDescription>
                Verify supported vs. contradicted claims before approving publication.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <VerificationTab verification={verification} />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Collected Sources ({sources.length})</CardTitle>
            </CardHeader>
            <CardContent>
              <SourcesTab sources={sources} />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <History className="h-4 w-4 text-primary" />
                Review Audit History ({reviewHistory.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {reviewHistory.length === 0 ? (
                <p className="text-xs text-muted-foreground">No prior review decisions recorded.</p>
              ) : (
                reviewHistory.map((item) => (
                  <div
                    key={item.id}
                    className="rounded-lg border border-border bg-background/60 p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <StatusBadge status={item.decision} />
                      <span className="text-muted-foreground">{formatDateTime(item.created_at)}</span>
                    </div>
                    {item.reviewer_comments ? (
                      <p className="mt-2 text-foreground">{item.reviewer_comments}</p>
                    ) : (
                      <p className="mt-2 italic text-muted-foreground">No comments attached.</p>
                    )}
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card className="sticky top-20">
            <CardHeader>
              <CardTitle>Reviewer Decision Panel</CardTitle>
              <CardDescription>
                Backend persists every decision and enforces valid workflow transitions.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor="review-comment" className="text-sm font-medium text-foreground">
                  Reviewer Comments / Reason
                </label>
                <Textarea
                  id="review-comment"
                  rows={5}
                  disabled={!isReviewable || submitting}
                  value={comment}
                  onChange={(e) => {
                    setComment(e.target.value);
                    if (commentError) setCommentError("");
                  }}
                  placeholder="Provide verification notes, revision instructions, or rejection reason..."
                />
                {commentError ? (
                  <p className="flex items-center gap-1 text-xs text-rose-600">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    {commentError}
                  </p>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    Minimum 5 characters required for Revision Requests and Rejections.
                  </p>
                )}
              </div>

              <div className="space-y-2.5 pt-1">
                <Button
                  type="button"
                  variant="success"
                  className="w-full justify-start"
                  disabled={!isReviewable || submitting}
                  onClick={() => openDecisionDialog("approve")}
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Approve Report
                </Button>
                <Button
                  type="button"
                  variant="warning"
                  className="w-full justify-start"
                  disabled={!isReviewable || submitting}
                  onClick={() => openDecisionDialog("request_revision")}
                >
                  <RotateCcw className="h-4 w-4" />
                  Request Revision
                </Button>
                <Button
                  type="button"
                  variant="destructive"
                  className="w-full justify-start"
                  disabled={!isReviewable || submitting}
                  onClick={() => openDecisionDialog("reject")}
                >
                  <XCircle className="h-4 w-4" />
                  Reject Report
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(activeDecision)}
        onOpenChange={(open) => !open && setActiveDecision(null)}
        title={dialogMeta?.title}
        description={dialogMeta?.description}
        confirmLabel={dialogMeta?.confirmLabel}
        confirmVariant={dialogMeta?.confirmVariant}
        loading={submitting}
        onConfirm={handleConfirmDecision}
      >
        {comment.trim() ? (
          <div className="rounded-lg border border-border bg-muted/50 p-3 text-xs">
            <p className="font-semibold text-foreground">Attached Reviewer Comment:</p>
            <p className="mt-1 text-muted-foreground">{comment}</p>
          </div>
        ) : null}
      </ConfirmDialog>

      <PdfPreviewModal
        open={previewOpen}
        onOpenChange={setPreviewOpen}
        report={latestReport}
        onDownload={handleDownloadPdf}
      />
    </div>
  );
}
