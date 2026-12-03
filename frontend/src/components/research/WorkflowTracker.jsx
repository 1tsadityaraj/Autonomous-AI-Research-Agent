import React from "react";
import { AlertCircle, Check, Loader2 } from "lucide-react";
import { AGENT_STAGE_INDEX_MAP, WORKFLOW_STAGES } from "@/constants/research";
import { cn } from "@/utils/cn";

function resolveStageIndex(status, currentStage) {
  if (status === "completed") return 6;
  if (status === "awaiting_approval") return 5;
  if (currentStage && currentStage in AGENT_STAGE_INDEX_MAP) {
    return AGENT_STAGE_INDEX_MAP[currentStage];
  }
  if (status && status in AGENT_STAGE_INDEX_MAP) {
    return AGENT_STAGE_INDEX_MAP[status];
  }
  return 0;
}

export function WorkflowTracker({ status, currentStage }) {
  const activeIdx = resolveStageIndex(status, currentStage);
  const isFailed = status === "failed" || status === "cancelled";

  return (
    <div className="rounded-xl border border-border bg-card p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-foreground">Autonomous Pipeline Progress</h3>
          <p className="text-xs text-muted-foreground">
            7-stage LangGraph orchestration from planning to approved PDF report
          </p>
        </div>
      </div>

      <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-7">
        {WORKFLOW_STAGES.map((stage, idx) => {
          const isCompleted = status === "completed" || idx < activeIdx;
          const isCurrent = !isCompleted && idx === activeIdx;

          return (
            <li
              key={stage.key}
              className={cn(
                "relative flex flex-col gap-1.5 rounded-lg border p-3 transition-colors",
                isCompleted &&
                  "border-emerald-200 bg-emerald-50/50 dark:border-emerald-900/60 dark:bg-emerald-950/30",
                isCurrent &&
                  !isFailed &&
                  "border-primary/40 bg-primary/5 ring-1 ring-primary/20",
                isCurrent &&
                  isFailed &&
                  "border-rose-300 bg-rose-50/60 dark:border-rose-900/60 dark:bg-rose-950/30",
                !isCompleted && !isCurrent && "border-border bg-background/60 opacity-75"
              )}
            >
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                  Step {idx + 1}
                </span>
                {isCompleted ? (
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-white">
                    <Check className="h-3 w-3" />
                  </span>
                ) : isCurrent && isFailed ? (
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-rose-600 text-white">
                    <AlertCircle className="h-3 w-3" />
                  </span>
                ) : isCurrent ? (
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-primary text-primary-foreground">
                    <Loader2 className="h-3 w-3 animate-spin" />
                  </span>
                ) : (
                  <span className="h-2.5 w-2.5 rounded-full bg-muted-foreground/30" />
                )}
              </div>
              <p className="text-xs font-semibold text-foreground">{stage.label}</p>
              <p className="text-[11px] leading-snug text-muted-foreground">{stage.description}</p>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
