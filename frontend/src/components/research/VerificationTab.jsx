import React from "react";
import { AlertTriangle, CheckCircle2, ExternalLink, ShieldAlert } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { EmptyState } from "@/components/common/EmptyState";
import { formatPercent } from "@/utils/formatters";

function EvidenceList({ items, tone }) {
  const isConflict = tone === "conflict";
  return (
    <div
      className={`rounded-lg border p-3 ${
        isConflict
          ? "border-rose-200 bg-rose-50/60 dark:border-rose-900/50 dark:bg-rose-950/30"
          : "border-emerald-200 bg-emerald-50/50 dark:border-emerald-900/50 dark:bg-emerald-950/30"
      }`}
    >
      <p
        className={`mb-1.5 flex items-center gap-1.5 text-xs font-semibold ${
          isConflict
            ? "text-rose-800 dark:text-rose-300"
            : "text-emerald-800 dark:text-emerald-300"
        }`}
      >
        {isConflict ? (
          <>
            <AlertTriangle className="h-3.5 w-3.5" />
            Contradicting Evidence / Conflict Detected
          </>
        ) : (
          <>
            <CheckCircle2 className="h-3.5 w-3.5" />
            Supporting Evidence
          </>
        )}
      </p>
      <ul
        className={`space-y-1.5 text-xs ${
          isConflict
            ? "text-rose-900/90 dark:text-rose-200/90"
            : "text-emerald-900/90 dark:text-emerald-200/90"
        }`}
      >
        {items.map((ev, index) => {
          const text =
            ev?.excerpt ||
            ev?.evidence_text ||
            ev?.summary ||
            ev?.title ||
            ev?.url ||
            JSON.stringify(ev);
          return (
            <li key={index} className="flex flex-wrap items-center gap-2">
              <span>
                {ev?.citation_number ? `[${ev.citation_number}] ` : ""}
                {text}
              </span>
              {ev?.url ? (
                <a
                  href={ev.url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="inline-flex items-center gap-1 underline"
                >
                  Source
                  <ExternalLink className="h-3 w-3" />
                </a>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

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
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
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
              <p className="text-xs text-muted-foreground">Partially Supported</p>
              <p className="mt-1 text-xl font-bold text-amber-600 dark:text-amber-400">
                {summary.partially_supported_claims}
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
          <Card className="col-span-2 md:col-span-1">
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
                <EvidenceList items={claim.supporting_evidence} tone="support" />
              ) : null}

              {claim.contradicting_evidence?.length > 0 ? (
                <EvidenceList items={claim.contradicting_evidence} tone="conflict" />
              ) : null}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
