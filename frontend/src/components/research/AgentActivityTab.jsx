import React from "react";
import { Bot, Clock } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatDateTime, formatDuration, humanizeKey } from "@/utils/formatters";

export function AgentActivityTab({ tasks = [] }) {
  if (!tasks.length) {
    return (
      <EmptyState
        icon={Bot}
        title="No decomposed subtasks recorded yet"
        description="Subtasks appear once the Planner Agent breaks the research objective into actionable work items."
      />
    );
  }

  return (
    <div className="grid gap-3">
      {tasks.map((task) => {
        const durationSec =
          task.created_at && task.completed_at
            ? (new Date(task.completed_at).getTime() - new Date(task.created_at).getTime()) / 1000
            : null;

        return (
          <Card key={task.id}>
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Task #{task.task_order}</Badge>
                  <CardTitle className="text-sm">{task.title}</CardTitle>
                </div>
                <StatusBadge status={task.status} />
              </div>
            </CardHeader>
            <CardContent className="space-y-2 text-xs text-muted-foreground">
              <p>
                <span className="font-medium text-foreground">Assigned Agent:</span>{" "}
                {humanizeKey(task.assigned_agent)}
              </p>
              {task.description ? (
                <p className="rounded-lg bg-muted/50 px-3 py-2 text-foreground">
                  {task.description}
                </p>
              ) : null}
              <div className="flex flex-wrap items-center gap-4 pt-1">
                <span>Created {formatDateTime(task.created_at)}</span>
                {task.completed_at ? (
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5" />
                    Completed in {formatDuration(durationSec)}
                  </span>
                ) : null}
              </div>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
