import React from "react";
import { Bot, Clock, FileSearch } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatDuration } from "@/utils/formatters";

export function AgentActivityTab({ tasks = [], totalTasksCount = 0, completedTasksCount = 0, isDemoData = false }) {
  if (!tasks.length) {
    return (
      <EmptyState
        icon={Bot}
        title="Task breakdown not yet exposed per-task"
        description={
          totalTasksCount > 0
            ? `Backend reports ${completedTasksCount} of ${totalTasksCount} agent tasks completed. Detailed sub-task rows require a dedicated /agent/research/{session_id}/tasks endpoint.`
            : "Agent sub-tasks will appear here once the Planner Agent finishes decomposing the research query."
        }
      />
    );
  }

  return (
    <div className="space-y-4">
      {isDemoData ? (
        <p className="text-xs text-muted-foreground">
          Showing sample multi-agent task execution breakdown.
        </p>
      ) : null}
      <div className="grid gap-3">
        {tasks.map((task) => (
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
                {task.agent_role}
              </p>
              {task.query ? (
                <p className="rounded-lg bg-muted/50 px-3 py-2 font-mono text-[11px] text-foreground">
                  {task.query}
                </p>
              ) : null}
              <div className="flex flex-wrap items-center gap-4 pt-1">
                <span className="inline-flex items-center gap-1">
                  <FileSearch className="h-3.5 w-3.5" />
                  {task.sources_collected ?? 0} sources
                </span>
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5" />
                  {formatDuration(task.duration_seconds)}
                </span>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
