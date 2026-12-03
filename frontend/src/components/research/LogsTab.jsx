import React from "react";
import { Terminal } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatDateTime, formatDuration, humanizeKey } from "@/utils/formatters";

export function LogsTab({ executions = [] }) {
  if (!executions.length) {
    return (
      <EmptyState
        icon={Terminal}
        title="No agent execution records yet"
        description="Start and completion timestamps, execution durations, and token usage per agent appear here as the LangGraph workflow executes."
      />
    );
  }

  return (
    <Card>
      <CardContent className="p-0">
        <div className="divide-y divide-border font-mono text-xs">
          {executions.map((entry) => (
            <div
              key={entry.id}
              className="flex flex-col gap-2 px-4 py-3.5 sm:flex-row sm:items-start sm:justify-between"
            >
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="outline">{humanizeKey(entry.agent_name)}</Badge>
                  <Badge
                    variant={
                      entry.status === "completed"
                        ? "success"
                        : entry.status === "failed"
                        ? "danger"
                        : "info"
                    }
                  >
                    {entry.status}
                  </Badge>
                  <span className="text-muted-foreground">
                    Started {formatDateTime(entry.started_at)}
                  </span>
                  {entry.completed_at ? (
                    <span className="text-muted-foreground">
                      • Completed {formatDateTime(entry.completed_at)}
                    </span>
                  ) : null}
                </div>
                {entry.error_message ? (
                  <p className="text-rose-600 dark:text-rose-400">Error: {entry.error_message}</p>
                ) : null}
                {entry.output_data && Object.keys(entry.output_data).length > 0 ? (
                  <p className="text-muted-foreground">
                    Output:{" "}
                    {Object.entries(entry.output_data)
                      .map(([k, v]) => `${k}=${typeof v === "object" ? JSON.stringify(v) : v}`)
                      .join(" • ")}
                  </p>
                ) : null}
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-3 text-muted-foreground">
                {entry.execution_time !== null && entry.execution_time !== undefined ? (
                  <span>{formatDuration(entry.execution_time)}</span>
                ) : null}
                {entry.tokens_used ? <span>{entry.tokens_used} tokens</span> : null}
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
