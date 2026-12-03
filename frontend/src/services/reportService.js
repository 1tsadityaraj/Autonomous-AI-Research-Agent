import { API_BASE_URL, apiClient } from "@/services/api";

function extractFilenameFromHeader(disposition, fallback) {
  if (!disposition) return fallback;
  const utf8Match = /filename\*=UTF-8''([^;]+)/i.exec(disposition);
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1].replace(/["']/g, ""));
    } catch {
      return utf8Match[1].replace(/["']/g, "");
    }
  }
  const simpleMatch = /filename="?([^";]+)"?/i.exec(disposition);
  return simpleMatch?.[1] || fallback;
}

/**
 * List generated PDF reports across all sessions: GET /api/v1/reports
 */
export async function listReportsCatalog({
  status = "all",
  search = "",
  page = 1,
  pageSize = 20,
} = {}) {
  const params = { page, page_size: pageSize };
  if (status && status !== "all") params.status = status;
  if (search && search.trim()) params.search = search.trim();
  const response = await apiClient.get("/reports", { params });
  return response.data;
}

/**
 * Trigger PDF report generation for a session: POST /api/v1/reports/{session_id}/generate
 */
export async function generateSessionReport(sessionId) {
  const response = await apiClient.post(`/reports/${encodeURIComponent(sessionId)}/generate`);
  return response.data;
}

/**
 * Fetch all report versions for a session: GET /api/v1/reports/{session_id}/history
 */
export async function getSessionReportHistory(sessionId) {
  const response = await apiClient.get(`/reports/${encodeURIComponent(sessionId)}/history`);
  return response.data;
}

/**
 * Fetch metadata for a single report: GET /api/v1/reports/{report_id}
 */
export async function getReportMetadata(reportId) {
  const response = await apiClient.get(`/reports/${encodeURIComponent(reportId)}`);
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
 * Fetch binary PDF Blob cleanly via Axios for preview or download.
 */
export async function fetchReportPdfBlob(reportId, sessionId, fallbackFilename = "research-report.pdf") {
  const response = await apiClient.get(`/reports/${encodeURIComponent(reportId)}/download`, {
    params: sessionId ? { session_id: sessionId } : undefined,
    responseType: "blob",
  });
  const disposition = response.headers?.["content-disposition"];
  const filename = extractFilenameFromHeader(disposition, fallbackFilename);
  const blob = new Blob([response.data], { type: "application/pdf" });
  return { blob, filename };
}

/**
 * Download report PDF binary Blob and trigger browser save using Content-Disposition filename.
 */
export async function downloadReportPdf(reportId, sessionId, fallbackFilename = "research-report.pdf") {
  const { blob, filename } = await fetchReportPdfBlob(reportId, sessionId, fallbackFilename);
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
  return filename;
}
