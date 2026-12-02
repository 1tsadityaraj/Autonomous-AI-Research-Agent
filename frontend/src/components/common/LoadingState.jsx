import React from "react";
import { Loader2 } from "lucide-react";

export function LoadingState({ label = "Loading research workspace...", rows = 3 }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin text-primary" />
        <span>{label}</span>
      </div>
      <div className="space-y-3">
        {Array.from({ length: rows }).map((_, index) => (
          <div
            key={index}
            className="h-20 w-full animate-pulse rounded-xl border border-border bg-muted/60"
          />
        ))}
      </div>
    </div>
  );
}
