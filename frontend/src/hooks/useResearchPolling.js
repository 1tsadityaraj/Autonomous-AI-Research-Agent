import { useCallback, useEffect, useRef, useState } from "react";
import { ACTIVE_SESSION_STATUSES } from "@/constants/research";
import { getResearchSessionStatus } from "@/services/researchService";

/**
 * Polls GET /api/v1/agent/research/{session_id} while the session is in an active state.
 * Also prepared with an SSE hook option when /agent/research/{session_id}/stream becomes available.
 */
export function useResearchPolling(sessionId, intervalMs = 4000) {
  const [statusData, setStatusData] = useState(null);
  const [isDemoData, setIsDemoData] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null);
  const timerRef = useRef(null);

  const fetchStatus = useCallback(async () => {
    if (!sessionId) return null;
    try {
      const result = await getResearchSessionStatus(sessionId);
      setStatusData(result.data);
      setIsDemoData(Boolean(result.isDemoData));
      setError(null);
      setLastUpdatedAt(new Date().toISOString());
      return result.data;
    } catch (err) {
      setError(err.normalized?.message || "Failed to load research session status.");
      return null;
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    setLoading(true);
    fetchStatus();
  }, [fetchStatus]);

  useEffect(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    const currentStatus = statusData?.status;
    const isActive = !currentStatus || ACTIVE_SESSION_STATUSES.has(currentStatus);

    if (!sessionId || !isActive || isDemoData) {
      return undefined;
    }

    timerRef.current = setInterval(() => {
      fetchStatus();
    }, intervalMs);

    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, [sessionId, statusData?.status, intervalMs, fetchStatus, isDemoData]);

  return {
    statusData,
    isDemoData,
    loading,
    error,
    lastUpdatedAt,
    refresh: fetchStatus,
    isPollingActive: Boolean(
      statusData?.status && ACTIVE_SESSION_STATUSES.has(statusData.status) && !isDemoData
    ),
  };
}
