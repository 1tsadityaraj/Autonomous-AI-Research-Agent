import { API_BASE_URL, apiClient, ENABLE_DEMO_FALLBACK } from "@/services/api";
import { MOCK_REPORTS } from "@/services/mockAdapter";

/**
 * Trigger PDF report generation for a session: POST /api/v1/reports/{session_id}/generate
 */
export async function generateSessionReport(sessionId) {
  const response = await apiClient.post(`/reports/${sessionId}/generate`);
  return response.data;
}

/**
 * Fetch all report versions for a session: GET /api/v1/reports/{session_id}/history
 */
export async function getSessionReportHistory(sessionId) {
  try {
    const response = await apiClient.get(`/reports/${sessionId}/history`);
    return {
      ...response.data,
      isDemoData: false,
    };
  } catch (error) {
    if (ENABLE_DEMO_FALLBACK) {
      const matches = MOCK_REPORTS.filter((r) => r.session_id === sessionId);
      if (matches.length > 0) {
        return {
          session_id: sessionId,
          total_versions: matches.length,
          reports: matches,
          isDemoData: true,
        };
      }
    }
    throw error;
  }
}

/**
 * Fetch metadata for a single report: GET /api/v1/reports/{report_id}
 */
export async function getReportMetadata(reportId) {
  const response = await apiClient.get(`/reports/${reportId}`);
  return response.data;
}

/**
 * Build direct PDF download URL matching GET /api/v1/reports/{report_id}/download
 */
export function getReportDownloadUrl(reportId, sessionId) {
  const base = API_BASE_URL.replace(/\/$/, "");
  const query = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
  return `${base}/reports/${encodeURIComponent(reportId)}/download${query}`;
}

/**
 * Download report PDF blob cleanly via Axios.
 */
export async function downloadReportPdf(reportId, sessionId, filename = "research-report.pdf") {
  const response = await apiClient.get(`/reports/${reportId}/download`, {
    params: sessionId ? { session_id: sessionId } : undefined,
    responseType: "blob",
  });
  const blob = new Blob([response.data], { type: "application/pdf" });
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
  return true;
}

/**
 * List available reports across known sessions (uses /reports/{session_id}/history or demo catalog).
 */
export async function listReportsCatalog(recentSessions = []) {
  const collected = [];
  for (const entry of recentSessions) {
    try {
      const history = await getSessionReportHistory(entry.session_id);
      if (Array.isArray(history.reports)) {
        collected.push(...history.reports);
      }
    } catch {
      // Session may not have generated reports yet.
    }
  }

  if (collected.length > 0) {
    return {
      reports: collected,
      isDemoData: false,
    };
  }

  if (ENABLE_DEMO_FALLBACK) {
    return {
      reports: MOCK_REPORTS,
      isDemoData: true,
      notice:
        "Displaying sample report records. Generate a live report inside a completed session or ensure PostgreSQL + ReportLab backend is running.",
    };
  }

  return {
    reports: [],
    isDemoData: false,
  };
}
