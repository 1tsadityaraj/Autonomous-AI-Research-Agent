import React, { useEffect, useState } from "react";
import { Download, FileText, Loader2 } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/common/StatusBadge";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { fetchReportPdfBlob } from "@/services/reportService";
import { formatDateTime } from "@/utils/formatters";

export function PdfPreviewModal({ open, onOpenChange, report, onDownload }) {
  const [blobUrl, setBlobUrl] = useState(null);
  const [loadingPdf, setLoadingPdf] = useState(false);
  const [previewError, setPreviewError] = useState(null);

  useEffect(() => {
    let active = true;
    let objectUrl = null;

    if (!open || !report?.pdf_available) {
      setBlobUrl(null);
      setPreviewError(null);
      return undefined;
    }

    setLoadingPdf(true);
    setPreviewError(null);

    fetchReportPdfBlob(report.id, report.session_id)
      .then(({ blob }) => {
        if (!active) return;
        objectUrl = window.URL.createObjectURL(blob);
        setBlobUrl(objectUrl);
      })
      .catch((err) => {
        if (!active) return;
        setPreviewError(err.normalized?.message || "Failed to load PDF preview.");
      })
      .finally(() => {
        if (active) setLoadingPdf(false);
      });

    return () => {
      active = false;
      if (objectUrl) {
        window.URL.revokeObjectURL(objectUrl);
      }
    };
  }, [open, report?.id, report?.session_id, report?.pdf_available]);

  if (!report) return null;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl">
        <DialogHeader>
          <div className="flex flex-wrap items-center gap-2">
            <DialogTitle className="pr-6">{report.title}</DialogTitle>
            <StatusBadge status={report.status} />
          </div>
          <DialogDescription>
            Version v{report.version} • Updated {formatDateTime(report.updated_at)}
          </DialogDescription>
        </DialogHeader>

        {loadingPdf ? (
          <div className="flex h-[55vh] items-center justify-center rounded-lg border border-border bg-muted/30">
            <Loader2 className="mr-2 h-5 w-5 animate-spin text-primary" />
            <span className="text-sm text-muted-foreground">Streaming PDF preview...</span>
          </div>
        ) : previewError ? (
          <ErrorBanner title="Preview Unavailable" message={previewError} />
        ) : blobUrl ? (
          <div className="h-[60vh] w-full overflow-hidden rounded-lg border border-border bg-muted">
            <iframe
              title={`PDF Preview - ${report.title}`}
              src={blobUrl}
              className="h-full w-full"
            />
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/40 px-6 py-12 text-center">
            <FileText className="mb-3 h-10 w-10 text-muted-foreground" />
            <p className="text-sm font-semibold text-foreground">
              PDF file has not been generated for this report version
            </p>
            <p className="mt-1 max-w-md text-xs text-muted-foreground">
              {report.executive_summary ||
                "Trigger PDF generation on the research session detail page first."}
            </p>
          </div>
        )}

        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
          <Button
            type="button"
            disabled={!report.pdf_available}
            onClick={() => onDownload?.(report)}
          >
            <Download className="h-4 w-4" />
            Download PDF
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
