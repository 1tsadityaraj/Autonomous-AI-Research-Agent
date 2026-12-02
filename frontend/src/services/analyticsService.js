import { apiClient, ENABLE_DEMO_FALLBACK } from "@/services/api";
import { MOCK_ANALYTICS } from "@/services/mockAdapter";

/**
 * Fetch platform analytics summary.
 * Currently backend does not expose an aggregate /analytics/summary endpoint,
 * so this tries the expected endpoint and falls back to clearly labeled sample analytics.
 */
export async function getAnalyticsSummary() {
  try {
    const response = await apiClient.get("/analytics/summary", { timeout: 4000 });
    return {
      ...response.data,
      isSampleData: false,
    };
  } catch {
    if (ENABLE_DEMO_FALLBACK) {
      return {
        ...MOCK_ANALYTICS,
        isSampleData: true,
        notice:
          "Aggregate analytics API (/api/v1/analytics/summary) is not yet implemented on the backend. Showing clearly labeled sample metrics for workspace preview.",
      };
    }
    return {
      isSampleData: false,
      unavailable: true,
    };
  }
}
