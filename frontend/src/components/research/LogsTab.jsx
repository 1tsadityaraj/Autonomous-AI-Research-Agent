import React from "react";
import { Terminal } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatDateTime } from "@/utils/formatters";

export function LogsTab({ logs = [] }) {
  if (!logs.length) {
    return (
      <EmptyState
        icon={Terminal}
        title="Execution logs stream unavailable"
        description="Per-step agent execution logs require a /agent/research/{session_id}/executions endpoint on the backend. Summary status polling remains active."
      />
    );
  }

  return (
    <Card>
      <CardContent className="p-0">
        <div className="divide-y divide-border font-mono text-xs">
          {logs.map((entry) => (
            <div
              key={entry.id}
              className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-muted-foreground">{formatDateTime(entry.timestamp)}</span>
                  <Badge variant="outline">{entry.agent_name}</Badge>
                  <Badge variant={entry.status === "completed" ? "success" : "warning"}>
                    {entry.status}
                  </Badge>
                </div>
                <p className="text-foreground">{entry.message}</p>
              </div>
              {entry.duration_ms ? (
                <span className="shrink-0 text-muted-foreground">{entry.duration_ms}ms</span>
              ) : null}
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
