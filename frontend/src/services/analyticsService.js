import { apiClient } from "@/services/api";

/**
 * Fetch real platform analytics summary from GET /api/v1/analytics/summary.
 */
export async function getAnalyticsSummary() {
  const response = await apiClient.get("/analytics/summary");
  return response.data;
}
