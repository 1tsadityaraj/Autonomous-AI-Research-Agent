import React from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatPercent } from "@/utils/formatters";

export function VerificationTab({ verification }) {
  const summary = verification?.summary;
  const claims = verification?.claims || [];

  if (!claims.length && (!summary || summary.total_claims_extracted === 0)) {
    return (
      <EmptyState
        icon={ShieldAlert}
        title="No verified claims yet"
        description="Claims extracted from findings and audited against supporting and contradicting sources will appear here."
      />
    );
  }

  return (
    <div className="space-y-5">
      {summary ? (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Card>
            <CardContent className="p-4">
              <p className="text-xs text-muted-foreground">Claims Audited</p>
              <p className="mt-1 text-xl font-bold">{summary.total_claims_extracted}</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <p className="text-xs text-muted-foreground">Supported</p>
              <p className="mt-1 text-xl font-bold text-emerald-600 dark:text-emerald-400">
                {summary.supported_claims}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <p className="text-xs text-muted-foreground">Contradicted</p>
              <p className="mt-1 text-xl font-bold text-rose-600 dark:text-rose-400">
                {summary.contradicted_claims}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <p className="text-xs text-muted-foreground">Citation Coverage</p>
              <p className="mt-1 text-xl font-bold">
                {formatPercent(summary.citation_coverage_percentage, 1)}
              </p>
            </CardContent>
          </Card>
        </div>
      ) : null}

      <div className="space-y-3">
        {claims.map((claim) => (
          <Card key={claim.id}>
            <CardContent className="space-y-3 p-4 sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <StatusBadge status={claim.verification_status} domain="verification" />
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Badge variant="outline">
                    Confidence: {formatPercent((claim.confidence_score || 0) * 100)}
                  </Badge>
                  <Badge variant="secondary">
                    {claim.independent_source_count} independent source(s)
                  </Badge>
                </div>
              </div>

              <p className="text-sm font-medium text-foreground">{claim.claim_text}</p>

              {claim.verification_notes ? (
                <p className="text-xs text-muted-foreground">{claim.verification_notes}</p>
              ) : null}

              {claim.supporting_evidence?.length > 0 ? (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3 dark:border-emerald-900/50 dark:bg-emerald-950/30">
                  <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-emerald-800 dark:text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Supporting Evidence
                  </p>
                  <ul className="space-y-1 text-xs text-emerald-900/90 dark:text-emerald-200/90">
                    {claim.supporting_evidence.map((ev, index) => (
                      <li key={index}>
                        {ev.citation_number ? `[${ev.citation_number}] ` : ""}
                        {ev.excerpt || ev.summary || JSON.stringify(ev)}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {claim.contradicting_evidence?.length > 0 ? (
                <div className="rounded-lg border border-rose-200 bg-rose-50/60 p-3 dark:border-rose-900/50 dark:bg-rose-950/30">
                  <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-rose-800 dark:text-rose-300">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Contradicting Evidence / Conflict Detected
                  </p>
                  <ul className="space-y-1 text-xs text-rose-900/90 dark:text-rose-200/90">
                    {claim.contradicting_evidence.map((ev, index) => (
                      <li key={index}>
                        {ev.citation_number ? `[${ev.citation_number}] ` : ""}
                        {ev.excerpt || ev.summary || JSON.stringify(ev)}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
