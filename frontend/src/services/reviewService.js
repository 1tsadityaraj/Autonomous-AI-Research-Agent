import { apiClient, ENABLE_DEMO_FALLBACK } from "@/services/api";
import { MOCK_REPORTS, MOCK_SESSIONS } from "@/services/mockAdapter";

/**
 * List sessions/reports awaiting human review.
 * Note: Dedicated review endpoints (Prompt 9) are not yet added to backend/app/api/routes.
 * This service attempts GET /reviews/pending first, checks known session statuses, and falls back
 * honestly to sample review items when demo mode is enabled.
 */
export async function listPendingReviews(recentSessions = []) {
  try {
    const response = await apiClient.get("/reviews/pending", { timeout: 5000 });
    const items = Array.isArray(response.data) ? response.data : response.data?.reviews || [];
    return {
      reviews: items,
      backendSupported: true,
      isDemoData: false,
    };
  } catch {
    const livePending = [];
    for (const entry of recentSessions) {
      try {
        const res = await apiClient.get(`/agent/research/${entry.session_id}`, { timeout: 4000 });
        if (res.data?.status === "awaiting_approval") {
          livePending.push({
            ...entry,
            ...res.data,
            report_id: entry.report_id || null,
          });
        }
      } catch {
        // Ignore unavailable individual items.
      }
    }

    if (livePending.length > 0) {
      return {
        reviews: livePending,
        backendSupported: false,
        isDemoData: false,
        notice:
          "Live awaiting_approval sessions loaded. Dedicated review mutation endpoints (/reviews/pending, /approve, /revise, /reject) are pending backend implementation.",
      };
    }

    if (ENABLE_DEMO_FALLBACK) {
      const demoPending = MOCK_SESSIONS.filter((s) => s.status === "awaiting_approval").map(
        (session) => {
          const report = MOCK_REPORTS.find((r) => r.session_id === session.session_id);
          return {
            ...session,
            report,
            isDemoData: true,
          };
        }
      );
      return {
        reviews: demoPending,
        backendSupported: false,
        isDemoData: true,
        notice:
          "Sample pending review queue shown. Dedicated human-review backend endpoints are not yet connected.",
      };
    }

    return {
      reviews: [],
      backendSupported: false,
      isDemoData: false,
    };
  }
}

/**
 * Submit a human review decision (approve | request_revision | reject).
 * Never silently marks a session completed when backend review endpoints are missing.
 */
export async function submitReviewDecision({ sessionId, reportId, decision, comment, reviewer }) {
  const endpointMap = {
    approve: `/reviews/${reportId || sessionId}/approve`,
    request_revision: `/reviews/${reportId || sessionId}/revise`,
    reject: `/reviews/${reportId || sessionId}/reject`,
  };

  const target = endpointMap[decision];
  if (!target) {
    throw new Error(`Unsupported review decision: ${decision}`);
  }

  const response = await apiClient.post(target, {
    session_id: sessionId,
    report_id: reportId,
    decision,
    comment: comment?.trim() || "",
    reviewer: reviewer || "Research Reviewer",
  });
  return response.data;
}
