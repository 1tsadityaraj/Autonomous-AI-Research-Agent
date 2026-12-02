import { apiClient, ENABLE_DEMO_FALLBACK } from "@/services/api";
import {
  MOCK_EXECUTION_LOGS_BY_SESSION,
  MOCK_FINDINGS_BY_SESSION,
  MOCK_SESSIONS,
  MOCK_SOURCES_BY_SESSION,
  MOCK_TASKS_BY_SESSION,
  MOCK_VERIFICATION_BY_SESSION,
} from "@/services/mockAdapter";

/**
 * Start an autonomous research session via POST /api/v1/agent/research.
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
  try {
    const response = await apiClient.get(`/agent/research/${sessionId}`);
    return {
      data: response.data,
      isDemoData: false,
    };
  } catch (error) {
    if (ENABLE_DEMO_FALLBACK) {
      const mock = MOCK_SESSIONS.find((s) => s.session_id === sessionId);
      if (mock) {
        return { data: mock, isDemoData: true };
      }
    }
    throw error;
  }
}

/**
 * Fetch sources collected for a session via GET /api/v1/research/{session_id}/sources.
 */
export async function getSessionSources(sessionId) {
  try {
    const response = await apiClient.get(`/research/${sessionId}/sources`);
    return { ...response.data, isDemoData: false };
  } catch (error) {
    if (ENABLE_DEMO_FALLBACK && MOCK_SOURCES_BY_SESSION[sessionId]) {
      const sources = MOCK_SOURCES_BY_SESSION[sessionId];
      return {
        session_id: sessionId,
        total_sources: sources.length,
        sources,
        isDemoData: true,
      };
    }
    return {
      session_id: sessionId,
      total_sources: 0,
      sources: [],
      isDemoData: false,
      error: error.normalized?.message || "Sources unavailable",
    };
  }
}

/**
 * Fetch claim verification summary and claims via GET /api/v1/research/{session_id}/verification.
 */
export async function getSessionVerification(sessionId) {
  try {
    const response = await apiClient.get(`/research/${sessionId}/verification`);
    return { ...response.data, isDemoData: false };
  } catch (error) {
    if (ENABLE_DEMO_FALLBACK && MOCK_VERIFICATION_BY_SESSION[sessionId]) {
      return { ...MOCK_VERIFICATION_BY_SESSION[sessionId], isDemoData: true };
    }
    return {
      session_id: sessionId,
      summary: {
        total_claims_extracted: 0,
        supported_claims: 0,
        partially_supported_claims: 0,
        contradicted_claims: 0,
        insufficient_evidence_claims: 0,
        unverified_claims: 0,
        independent_source_count: 0,
        citation_coverage_percentage: 0,
      },
      claims: [],
      isDemoData: false,
      error: error.normalized?.message || "Verification metrics unavailable",
    };
  }
}

/**
 * Fetch formatted citations via GET /api/v1/research/{session_id}/citations.
 */
export async function getSessionCitations(sessionId) {
  try {
    const response = await apiClient.get(`/research/${sessionId}/citations`);
    return { ...response.data, isDemoData: false };
  } catch {
    return {
      session_id: sessionId,
      total_citations: 0,
      citations: [],
      isDemoData: false,
    };
  }
}

/**
 * List research sessions.
 * Since GET /api/v1/research/sessions is not yet exposed in the backend, this tries the
 * expected endpoint first, hydrates any locally created session IDs from /agent/research/{id},
 * and uses the separated mock adapter when demo fallback is enabled.
 */
export async function listResearchSessions(recentSessions = []) {
  try {
    const response = await apiClient.get("/research/sessions", { timeout: 5000 });
    const items = Array.isArray(response.data) ? response.data : response.data?.sessions || [];
    return {
      sessions: items,
      isDemoData: false,
      endpointMissing: false,
    };
  } catch (error) {
    const hydrated = [];
    for (const entry of recentSessions) {
      try {
        const res = await apiClient.get(`/agent/research/${entry.session_id}`, { timeout: 4000 });
        hydrated.push({
          ...entry,
          ...res.data,
          created_at: entry.created_at || new Date().toISOString(),
        });
      } catch {
        // Keep locally known metadata only if backend cannot be reached for that session.
      }
    }

    if (hydrated.length > 0) {
      return {
        sessions: hydrated,
        isDemoData: false,
        endpointMissing: true,
        notice:
          "Showing sessions created in this browser. Bulk GET /api/v1/research/sessions is not yet implemented in the backend.",
      };
    }

    if (ENABLE_DEMO_FALLBACK) {
      return {
        sessions: MOCK_SESSIONS,
        isDemoData: true,
        endpointMissing: Boolean(error.normalized?.isNotImplemented),
        notice: error.normalized?.isNetworkError
          ? "Backend API unreachable — displaying sample sessions from demo adapter."
          : "Backend bulk session listing endpoint is not yet implemented — displaying sample demo sessions.",
      };
    }

    throw error;
  }
}

/**
 * Retrieve sub-tasks, findings, and logs when available (uses demo data only for demo sessions).
 */
export function getSessionSupplementaryDetails(sessionId, isDemoSession = false) {
  if (!isDemoSession) {
    return {
      tasks: [],
      findings: [],
      logs: [],
      tasksAvailable: false,
      findingsAvailable: false,
      logsAvailable: false,
    };
  }
  return {
    tasks: MOCK_TASKS_BY_SESSION[sessionId] || [],
    findings: MOCK_FINDINGS_BY_SESSION[sessionId] || [],
    logs: MOCK_EXECUTION_LOGS_BY_SESSION[sessionId] || [],
    tasksAvailable: Boolean(MOCK_TASKS_BY_SESSION[sessionId]?.length),
    findingsAvailable: Boolean(MOCK_FINDINGS_BY_SESSION[sessionId]?.length),
    logsAvailable: Boolean(MOCK_EXECUTION_LOGS_BY_SESSION[sessionId]?.length),
  };
}
