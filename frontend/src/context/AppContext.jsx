import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { checkBackendHealth } from "@/services/api";

const PREFS_STORAGE_KEY = "ara_workspace_prefs";
const LOCAL_SESSIONS_STORAGE_KEY = "ara_local_session_index";

const DEFAULT_PREFS = {
  defaultDepth: "standard",
  maxIterations: 3,
  pollingIntervalMs: 4000,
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

  const [recentSessionIds, setRecentSessionIds] = useState(() => {
    try {
      const raw = window.localStorage.getItem(LOCAL_SESSIONS_STORAGE_KEY);
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  });

  const [globalSearchQuery, setGlobalSearchQuery] = useState("");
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

  useEffect(() => {
    refreshHealth();
  }, [refreshHealth]);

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

  const registerSessionId = useCallback((sessionEntry) => {
    if (!sessionEntry?.session_id) return;
    setRecentSessionIds((prev) => {
      const filtered = prev.filter((item) => item.session_id !== sessionEntry.session_id);
      const next = [sessionEntry, ...filtered].slice(0, 25);
      try {
        window.localStorage.setItem(LOCAL_SESSIONS_STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage errors.
      }
      return next;
    });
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
        recentSessionIds,
        registerSessionId,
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
