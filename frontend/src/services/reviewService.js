import { apiClient } from "@/services/api";

/**
 * List sessions awaiting human approval via GET /api/v1/reviews/pending.
 */
export async function listPendingReviews() {
  const response = await apiClient.get("/reviews/pending");
  return response.data;
}

/**
 * Fetch complete draft review context, verification summary, and audit history:
 * GET /api/v1/reviews/{session_id}
 */
export async function getReviewDetail(sessionId) {
  const response = await apiClient.get(`/reviews/${encodeURIComponent(sessionId)}`);
  return response.data;
}

/**
 * Fetch audit history only: GET /api/v1/reviews/{session_id}/history
 */
export async function getReviewHistory(sessionId) {
  const response = await apiClient.get(`/reviews/${encodeURIComponent(sessionId)}/history`);
  return response.data;
}

/**
 * Approve report and transition session to completed: POST /api/v1/reviews/{session_id}/approve
 */
export async function approveReport(sessionId, comments = "") {
  const response = await apiClient.post(`/reviews/${encodeURIComponent(sessionId)}/approve`, {
    comments: comments?.trim() || null,
  });
  return response.data;
}

/**
 * Request agent revision with mandatory feedback: POST /api/v1/reviews/{session_id}/revise
 */
export async function requestRevision(sessionId, comments, triggerRerun = true) {
  const response = await apiClient.post(`/reviews/${encodeURIComponent(sessionId)}/revise`, {
    comments: comments.trim(),
    trigger_rerun: triggerRerun,
  });
  return response.data;
}

/**
 * Reject report with mandatory reason: POST /api/v1/reviews/{session_id}/reject
 */
export async function rejectReport(sessionId, reason) {
  const response = await apiClient.post(`/reviews/${encodeURIComponent(sessionId)}/reject`, {
    reason: reason.trim(),
  });
  return response.data;
}
