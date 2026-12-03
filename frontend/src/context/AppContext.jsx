import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { checkBackendHealth } from "@/services/api";
import { listPendingReviews } from "@/services/reviewService";

const PREFS_STORAGE_KEY = "ara_workspace_prefs";

const DEFAULT_PREFS = {
  defaultDepth: "standard",
  pollingIntervalMs: 3500,
  compactTables: false,
  notifyOnApproval: true,
  notifyOnCompletion: true,
  notifyOnFailure: true,
  reviewerName: "Research Lead",
  reviewerRole: "Principal Analyst",
};

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [preferences, setPreferences] = useState(() => {
    try {
      const raw = window.localStorage.getItem(PREFS_STORAGE_KEY);
      return raw ? { ...DEFAULT_PREFS, ...JSON.parse(raw) } : DEFAULT_PREFS;
    } catch {
      return DEFAULT_PREFS;
    }
  });

  const [globalSearchQuery, setGlobalSearchQuery] = useState("");
  const [workspaceVersion, setWorkspaceVersion] = useState(0);
  const [pendingReviewsCount, setPendingReviewsCount] = useState(0);
  const [backendStatus, setBackendStatus] = useState({
    reachable: false,
    databaseConnected: false,
    checked: false,
    lastCheckedAt: null,
  });

  const refreshHealth = useCallback(async () => {
    const status = await checkBackendHealth();
    setBackendStatus({
      ...status,
      checked: true,
      lastCheckedAt: new Date().toISOString(),
    });
    return status;
  }, []);

  const refreshPendingReviewsCount = useCallback(async () => {
    try {
      const res = await listPendingReviews();
      setPendingReviewsCount(res.total ?? res.reviews?.length ?? 0);
    } catch {
      setPendingReviewsCount(0);
    }
  }, []);

  const bumpWorkspaceVersion = useCallback(() => {
    setWorkspaceVersion((v) => v + 1);
  }, []);

  useEffect(() => {
    refreshHealth();
  }, [refreshHealth]);

  useEffect(() => {
    refreshPendingReviewsCount();
  }, [refreshPendingReviewsCount, workspaceVersion]);

  const updatePreferences = useCallback((patch) => {
    setPreferences((prev) => {
      const next = { ...prev, ...patch };
      try {
        window.localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage quota issues.
      }
      return next;
    });
  }, []);

  const resetPreferences = useCallback(() => {
    setPreferences(DEFAULT_PREFS);
    try {
      window.localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(DEFAULT_PREFS));
    } catch {
      // Ignore storage errors.
    }
  }, []);

  return (
    <AppContext.Provider
      value={{
        preferences,
        updatePreferences,
        resetPreferences,
        globalSearchQuery,
        setGlobalSearchQuery,
        backendStatus,
        refreshHealth,
        pendingReviewsCount,
        refreshPendingReviewsCount,
        workspaceVersion,
        bumpWorkspaceVersion,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used within AppProvider");
  }
  return ctx;
}
