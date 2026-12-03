import React, { createContext, useCallback, useContext, useState } from "react";

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const pushToast = useCallback(
    ({ title, description = "", tone = "info", durationMs = 4500 }) => {
      const id = `${Date.now()}-${Math.random().toString(16).slice(2, 8)}`;
      setToasts((prev) => [...prev.slice(-3), { id, title, description, tone }]);
      if (durationMs > 0) {
        setTimeout(() => dismissToast(id), durationMs);
      }
      return id;
    },
    [dismissToast]
  );

  const showSuccess = useCallback(
    (title, description = "") => pushToast({ title, description, tone: "success" }),
    [pushToast]
  );

  const showError = useCallback(
    (title, description = "") => pushToast({ title, description, tone: "error", durationMs: 6000 }),
    [pushToast]
  );

  const showInfo = useCallback(
    (title, description = "") => pushToast({ title, description, tone: "info" }),
    [pushToast]
  );

  return (
    <ToastContext.Provider
      value={{ toasts, pushToast, dismissToast, showSuccess, showError, showInfo }}
    >
      {children}
    </ToastContext.Provider>
  );
}

export function useToastNotification() {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToastNotification must be used within ToastProvider");
  }
  return ctx;
}
