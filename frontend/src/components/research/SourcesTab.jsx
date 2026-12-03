import React from "react";
import { ExternalLink, Globe, ShieldCheck } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatDateTime, formatShortDate, humanizeKey } from "@/utils/formatters";

export function SourcesTab({ sources = [] }) {
  if (!sources.length) {
    return (
      <EmptyState
        icon={Globe}
        title="No sources collected yet"
        description="As Tavily search and content extraction run, primary sources, credibility ratings, and URLs will appear here."
      />
    );
  }

  return (
    <div className="grid gap-3">
      {sources.map((source) => (
        <Card key={source.id}>
          <CardContent className="p-4 sm:p-5">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  {source.citation_number ? (
                    <Badge variant="outline">[{source.citation_number}]</Badge>
                  ) : null}
                  <StatusBadge status={source.credibility_status} domain="credibility" />
                  {source.source_type ? (
                    <Badge variant="secondary">{humanizeKey(source.source_type)}</Badge>
                  ) : null}
                  {source.has_extracted_content ? (
                    <Badge variant="success">Extracted</Badge>
                  ) : null}
                </div>
                <h4 className="text-sm font-semibold text-foreground">{source.title}</h4>
                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                  <span>{source.publisher || source.domain || "Unknown publisher"}</span>
                  {source.author ? <span>By {source.author}</span> : null}
                  {source.published_date ? (
                    <span>Published {formatShortDate(source.published_date)}</span>
                  ) : null}
                  {source.evaluated_at ? (
                    <span>Evaluated {formatDateTime(source.evaluated_at)}</span>
                  ) : null}
                </div>
              </div>

              {source.url ? (
                <a
                  href={source.url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-xs font-medium text-primary hover:bg-accent"
                >
                  Open Source
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              ) : null}
            </div>

            {source.evaluation_notes ? (
              <div className="mt-3 flex items-start gap-2 rounded-lg bg-muted/50 px-3 py-2 text-xs text-muted-foreground">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
                <span>{source.evaluation_notes}</span>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
