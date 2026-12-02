import React from "react";
import { Badge } from "@/components/ui/badge";
import {
  CREDIBILITY_STATUS_META,
  SESSION_STATUS_META,
  VERIFICATION_STATUS_META,
} from "@/constants/research";
import { humanizeKey } from "@/utils/formatters";

const DOT_COLOR_MAP = {
  neutral: "bg-slate-400",
  info: "bg-blue-500 animate-pulse",
  indigo: "bg-indigo-500 animate-pulse",
  amber: "bg-amber-500 animate-pulse",
  warning: "bg-orange-500",
  success: "bg-emerald-500",
  danger: "bg-rose-500",
};

export function StatusBadge({ status, domain = "session", className }) {
  const metaMap =
    domain === "verification"
      ? VERIFICATION_STATUS_META
      : domain === "credibility"
      ? CREDIBILITY_STATUS_META
      : SESSION_STATUS_META;

  const entry = metaMap[status] || {
    label: humanizeKey(status),
    tone: "neutral",
  };

  return (
    <Badge variant={entry.tone} className={className}>
      <span className={`h-1.5 w-1.5 rounded-full ${DOT_COLOR_MAP[entry.tone] || "bg-slate-400"}`} />
      <span>{entry.label}</span>
    </Badge>
  );
}
