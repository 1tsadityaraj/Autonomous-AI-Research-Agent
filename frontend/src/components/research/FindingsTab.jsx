import React from "react";
import { Lightbulb } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatPercent } from "@/utils/formatters";

export function FindingsTab({ findings = [], findingsCount = 0, isDemoData = false }) {
  if (!findings.length) {
    return (
      <EmptyState
        icon={Lightbulb}
        title="Synthesized findings details unavailable"
        description={
          findingsCount > 0
            ? `Backend reports ${findingsCount} structured finding(s) stored in PostgreSQL. A dedicated /research/{session_id}/findings endpoint is required to list individual finding cards.`
            : "Structured thematic findings synthesized by the Analysis Agent will appear here."
        }
      />
    );
  }

  return (
    <div className="space-y-4">
      {isDemoData ? (
        <p className="text-xs text-muted-foreground">
          Showing sample synthesized findings linked to numbered citations.
        </p>
      ) : null}
      <div className="grid gap-4">
        {findings.map((finding, idx) => (
          <Card key={finding.id}>
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-base">
                  {idx + 1}. {finding.section_title}
                </CardTitle>
                {finding.confidence !== undefined && finding.confidence !== null ? (
                  <Badge variant="info">
                    Confidence: {formatPercent(Number(finding.confidence) * 100)}
                  </Badge>
                ) : null}
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-sm leading-relaxed text-muted-foreground">{finding.summary}</p>
              {finding.citation_numbers?.length ? (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs font-medium text-foreground">Citations:</span>
                  {finding.citation_numbers.map((num) => (
                    <Badge key={num} variant="outline">
                      [{num}]
                    </Badge>
                  ))}
                </div>
              ) : null}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
