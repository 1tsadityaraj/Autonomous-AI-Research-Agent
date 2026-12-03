import React from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { useToastNotification } from "@/context/ToastContext";

export function Toaster() {
  const { toasts, dismissToast } = useToastNotification();

  if (!toasts.length) return null;

  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2"
    >
      {toasts.map((toast) => {
        const isError = toast.tone === "error";
        const isSuccess = toast.tone === "success";
        const Icon = isError ? AlertCircle : isSuccess ? CheckCircle2 : Info;

        return (
          <div
            key={toast.id}
            role="status"
            className={`flex items-start gap-2.5 rounded-xl border p-3.5 shadow-lg backdrop-blur-md ${
              isError
                ? "border-rose-200 bg-rose-50/95 text-rose-900 dark:border-rose-900 dark:bg-rose-950/95 dark:text-rose-100"
                : isSuccess
                ? "border-emerald-200 bg-emerald-50/95 text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/95 dark:text-emerald-100"
                : "border-border bg-card/95 text-card-foreground"
            }`}
          >
            <Icon className="mt-0.5 h-4 w-4 shrink-0" />
            <div className="min-w-0 flex-1 text-xs">
              <p className="font-semibold">{toast.title}</p>
              {toast.description ? (
                <p className="mt-0.5 opacity-90">{toast.description}</p>
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => dismissToast(toast.id)}
              aria-label="Dismiss notification"
              className="rounded p-0.5 opacity-60 hover:opacity-100"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
