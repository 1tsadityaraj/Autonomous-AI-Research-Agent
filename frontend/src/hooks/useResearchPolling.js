import { useCallback, useEffect, useRef, useState } from "react";
import { ACTIVE_SESSION_STATUSES } from "@/constants/research";
import { getResearchSessionStatus } from "@/services/researchService";

/**
 * Controlled polling hook for GET /api/v1/agent/research/{session_id}.
 * - Prevents overlapping in-flight requests.
 * - Stops automatically when reaching awaiting_approval or terminal statuses (completed/failed/cancelled).
 * - Cleans up timers on unmount or sessionId change.
 */
export function useResearchPolling(sessionId, intervalMs = 3500) {
  const [statusData, setStatusData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null);
  const timerRef = useRef(null);
  const inFlightRef = useRef(false);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const fetchStatus = useCallback(async () => {
    if (!sessionId || inFlightRef.current) return null;
    inFlightRef.current = true;
    try {
      const data = await getResearchSessionStatus(sessionId);
      if (!mountedRef.current) return null;
      setStatusData(data);
      setError(null);
      setLastUpdatedAt(new Date().toISOString());
      return data;
    } catch (err) {
      if (!mountedRef.current) return null;
      setError(err.normalized?.message || "Failed to load research session status.");
      return null;
    } finally {
      inFlightRef.current = false;
      if (mountedRef.current) {
        setLoading(false);
      }
    }
  }, [sessionId]);

  useEffect(() => {
    setStatusData(null);
    setError(null);
    setLoading(true);
    fetchStatus();
  }, [fetchStatus]);

  useEffect(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    const currentStatus = statusData?.status;
    const isActive = Boolean(currentStatus && ACTIVE_SESSION_STATUSES.has(currentStatus));

    if (!sessionId || !isActive) {
      return undefined;
    }

    timerRef.current = setInterval(() => {
      fetchStatus();
    }, Math.max(1500, intervalMs));

    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    };
  }, [sessionId, statusData?.status, intervalMs, fetchStatus]);

  return {
    statusData,
    loading,
    error,
    lastUpdatedAt,
    refresh: fetchStatus,
    isPollingActive: Boolean(
      statusData?.status && ACTIVE_SESSION_STATUSES.has(statusData.status)
    ),
  };
}
