import React from "react";
import { ExternalLink, Lightbulb } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatDateTime, formatPercent } from "@/utils/formatters";

export function FindingsTab({ findings = [] }) {
  if (!findings.length) {
    return (
      <EmptyState
        icon={Lightbulb}
        title="No synthesized findings yet"
        description="Findings extracted and synthesized from collected sources will appear here once analysis runs."
      />
    );
  }

  return (
    <div className="grid gap-4">
      {findings.map((finding, idx) => (
        <Card key={finding.id}>
          <CardHeader className="pb-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-base">
                {idx + 1}. {finding.topic}
              </CardTitle>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="info">
                  Confidence: {formatPercent((finding.confidence_score ?? 0) * 100)}
                </Badge>
                <Badge variant="secondary">
                  Relevance: {formatPercent((finding.relevance_score ?? 0) * 100)}
                </Badge>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            <p className="text-sm leading-relaxed text-foreground">{finding.finding_text}</p>
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2.5 text-xs text-muted-foreground">
              <div className="flex flex-wrap items-center gap-2">
                {finding.citation_number ? (
                  <Badge variant="outline">[{finding.citation_number}]</Badge>
                ) : null}
                <span>Source: {finding.source_title || "Persisted Source"}</span>
                {finding.source_url ? (
                  <a
                    href={finding.source_url}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="inline-flex items-center gap-1 text-primary hover:underline"
                  >
                    Visit
                    <ExternalLink className="h-3 w-3" />
                  </a>
                ) : null}
              </div>
              <span>{formatDateTime(finding.created_at)}</span>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
