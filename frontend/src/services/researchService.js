import { apiClient } from "@/services/api";

/**
 * Start a real autonomous research session via POST /api/v1/agent/research.
 */
export async function startResearchSession({ research_query, research_depth, title }) {
  const payload = {
    research_query: research_query.trim(),
    research_depth,
  };
  if (title && title.trim()) {
    payload.title = title.trim();
  }
  const response = await apiClient.post("/agent/research", payload);
  return response.data;
}

/**
 * Fetch live workflow progress via GET /api/v1/agent/research/{session_id}.
 */
export async function getResearchSessionStatus(sessionId) {
  const response = await apiClient.get(`/agent/research/${encodeURIComponent(sessionId)}`);
  return response.data;
}

/**
 * List, filter, search, and paginate persisted research sessions:
 * GET /api/v1/research/sessions
 */
export async function listResearchSessions({
  status = "all",
  search = "",
  sort = "newest",
  page = 1,
  pageSize = 12,
} = {}) {
  const params = {
    sort,
    page,
    page_size: pageSize,
  };
  if (status && status !== "all") {
    params.status = status;
  }
  if (search && search.trim()) {
    params.search = search.trim();
  }
  const response = await apiClient.get("/research/sessions", { params });
  return response.data;
}

/**
 * Fetch decomposed subtasks: GET /api/v1/research/{session_id}/tasks
 */
export async function getSessionTasks(sessionId) {
  const response = await apiClient.get(`/research/${encodeURIComponent(sessionId)}/tasks`);
  return response.data;
}

/**
 * Fetch synthesized findings: GET /api/v1/research/{session_id}/findings
 */
export async function getSessionFindings(sessionId) {
  const response = await apiClient.get(`/research/${encodeURIComponent(sessionId)}/findings`);
  return response.data;
}

/**
 * Fetch agent execution logs & telemetry: GET /api/v1/research/{session_id}/executions
 */
export async function getSessionExecutions(sessionId) {
  const response = await apiClient.get(`/research/${encodeURIComponent(sessionId)}/executions`);
  return response.data;
}

/**
 * Fetch sources collected for a session: GET /api/v1/research/{session_id}/sources
 */
export async function getSessionSources(sessionId) {
  const response = await apiClient.get(`/research/${encodeURIComponent(sessionId)}/sources`);
  return response.data;
}

/**
 * Fetch claim verification summary and claims: GET /api/v1/research/{session_id}/verification
 */
export async function getSessionVerification(sessionId) {
  const response = await apiClient.get(`/research/${encodeURIComponent(sessionId)}/verification`);
  return response.data;
}

/**
 * Fetch formatted citations linked to claims and findings: GET /api/v1/research/{session_id}/citations
 */
export async function getSessionCitations(sessionId) {
  const response = await apiClient.get(`/research/${encodeURIComponent(sessionId)}/citations`);
  return response.data;
}
