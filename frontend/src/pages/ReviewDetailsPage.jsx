import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  RotateCcw,
  XCircle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { StatusBadge } from "@/components/common/StatusBadge";
import { LoadingState } from "@/components/common/LoadingState";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { VerificationTab } from "@/components/research/VerificationTab";
import { SourcesTab } from "@/components/research/SourcesTab";
import { useApp } from "@/context/AppContext";
import {
  getResearchSessionStatus,
  getSessionSources,
  getSessionVerification,
} from "@/services/researchService";
import { getSessionReportHistory } from "@/services/reportService";
import { submitReviewDecision } from "@/services/reviewService";

const DECISION_META = {
  approve: {
    title: "Approve Research Report",
    description:
      "Confirm that verified claims, citations, and executive findings meet quality standards to finalize the session.",
    confirmLabel: "Confirm Approval",
    confirmVariant: "success",
    requiresComment: false,
  },
  request_revision: {
    title: "Request Agent Revision",
    description:
      "Return the draft to the multi-agent workflow with specific reviewer instructions for refinement.",
    confirmLabel: "Send Revision Request",
    confirmVariant: "warning",
    requiresComment: true,
  },
  reject: {
    title: "Reject Research Draft",
    description:
      "Reject this draft report and record mandatory justification for audit traceability.",
    confirmLabel: "Confirm Rejection",
    confirmVariant: "destructive",
    requiresComment: true,
  },
};

export function ReviewDetailsPage() {
  const { reviewId } = useParams();
  const { preferences } = useApp();
  const [session, setSession] = useState(null);
  const [isDemoData, setIsDemoData] = useState(false);
  const [verification, setVerification] = useState(null);
  const [sources, setSources] = useState([]);
  const [latestReport, setLatestReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState("");
  const [activeDecision, setActiveDecision] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [feedbackBanner, setFeedbackBanner] = useState(null);

  const loadReviewContext = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const statusRes = await getResearchSessionStatus(reviewId);
      setSession(statusRes.data);
      setIsDemoData(Boolean(statusRes.isDemoData));

      const [verRes, srcRes] = await Promise.all([
        getSessionVerification(reviewId),
        getSessionSources(reviewId),
      ]);
      setVerification(verRes);
      setSources(srcRes.sources || []);

      try {
        const repRes = await getSessionReportHistory(reviewId);
        setLatestReport(repRes.reports?.[0] || null);
      } catch {
        setLatestReport(null);
      }
    } catch (err) {
      setError(err.normalized?.message || "Failed to load review details.");
    } finally {
      setLoading(false);
    }
  }, [reviewId]);

  useEffect(() => {
    loadReviewContext();
  }, [loadReviewContext]);

  const openDecisionDialog = (decision) => {
    setCommentError("");
    const meta = DECISION_META[decision];
    if (meta.requiresComment && !comment.trim()) {
      setCommentError("Reviewer comments are required before requesting a revision or rejecting.");
      return;
    }
    setActiveDecision(decision);
  };

  const handleConfirmDecision = async () => {
    if (!activeDecision) return;
    const meta = DECISION_META[activeDecision];
    if (meta.requiresComment && !comment.trim()) {
      setCommentError("Please provide review feedback before submitting.");
      return;
    }

    setSubmitting(true);
    setFeedbackBanner(null);
    try {
      await submitReviewDecision({
        sessionId: reviewId,
        reportId: latestReport?.id,
        decision: activeDecision,
        comment,
        reviewer: preferences.reviewerName,
      });
      setActiveDecision(null);
      setFeedbackBanner({
        variant: "info",
        title: "Review Decision Recorded",
        message: "The backend confirmed your review decision and updated session state.",
      });
      await loadReviewContext();
    } catch (err) {
      setActiveDecision(null);
      const isMissingBackendRoute =
        err.normalized?.isNotImplemented || err.normalized?.isNetworkError;
      setFeedbackBanner({
        variant: "error",
        title: isMissingBackendRoute
          ? "Backend Human Review Endpoint Not Available"
          : "Failed to submit review decision",
        message: isMissingBackendRoute
          ? "Cannot persist approval/revision/rejection yet because dedicated review mutation routes (/api/v1/reviews/*) are not yet implemented or backend is offline. Session status was not altered."
          : err.normalized?.message || "Unable to submit review decision.",
      });
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <LoadingState label="Loading draft report and verification evidence..." rows={4} />;
  }

  if (error || !session) {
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
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              {session.title || "Research Draft Review"}
            </h1>
            <StatusBadge status={session.status} />
          </div>
          <p className="font-mono text-xs text-muted-foreground">Session ID: {reviewId}</p>
        </div>

        <Button asChild variant="outline" size="sm">
          <Link to={`/research/${reviewId}`}>Inspect Full Workflow</Link>
        </Button>
      </div>

      {isDemoData ? (
        <ErrorBanner
          variant="info"
          title="Sample Review Preview"
          message="Displaying sample verification & draft context. Approvals require live backend review routes."
        />
      ) : null}

      {feedbackBanner ? (
        <ErrorBanner
          variant={feedbackBanner.variant}
          title={feedbackBanner.title}
          message={feedbackBanner.message}
        />
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Draft Report + Evidence */}
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>Draft Executive Summary</CardTitle>
              <CardDescription>
                {latestReport
                  ? `Draft Report v${latestReport.version} • Status: ${latestReport.status}`
                  : "Prepared by Synthesis & Citation Engine"}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm leading-relaxed text-muted-foreground">
              <p className="text-foreground">
                {latestReport?.executive_summary ||
                  session.executive_summary ||
                  "Draft report metadata loaded from session verification state."}
              </p>
              {session.research_query ? (
                <div className="rounded-lg bg-muted/50 p-3 text-xs">
                  <span className="font-semibold text-foreground">Research Objective: </span>
                  {session.research_query}
                </div>
              ) : null}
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
        </div>

        {/* Review Decision Sidebar */}
        <div className="space-y-4">
          <Card className="sticky top-20">
            <CardHeader>
              <CardTitle>Reviewer Decision Panel</CardTitle>
              <CardDescription>
                Human sign-off is required before transitioning this session to completed.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor="review-comment" className="text-sm font-medium text-foreground">
                  Reviewer Comments
                </label>
                <Textarea
                  id="review-comment"
                  rows={5}
                  value={comment}
                  onChange={(e) => {
                    setComment(e.target.value);
                    if (commentError) setCommentError("");
                  }}
                  placeholder="Provide verification notes, required edits, or approval remarks..."
                />
                {commentError ? (
                  <p className="flex items-center gap-1 text-xs text-rose-600">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    {commentError}
                  </p>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    Mandatory for Revision Requests and Rejections.
                  </p>
                )}
              </div>

              <div className="space-y-2.5 pt-1">
                <Button
                  type="button"
                  variant="success"
                  className="w-full justify-start"
                  onClick={() => openDecisionDialog("approve")}
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Approve Report
                </Button>
                <Button
                  type="button"
                  variant="warning"
                  className="w-full justify-start"
                  onClick={() => openDecisionDialog("request_revision")}
                >
                  <RotateCcw className="h-4 w-4" />
                  Request Revision
                </Button>
                <Button
                  type="button"
                  variant="destructive"
                  className="w-full justify-start"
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
    </div>
  );
}
