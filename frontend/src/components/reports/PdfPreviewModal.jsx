import React from "react";
import { Download, FileText } from "lucide-react";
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
import { getReportDownloadUrl } from "@/services/reportService";
import { formatDateTime } from "@/utils/formatters";

export function PdfPreviewModal({ open, onOpenChange, report, onDownload }) {
  if (!report) return null;

  const pdfUrl = report.pdf_available
    ? getReportDownloadUrl(report.id, report.session_id)
    : null;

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

        {pdfUrl ? (
          <div className="h-[60vh] w-full overflow-hidden rounded-lg border border-border bg-muted">
            <iframe
              title={`PDF Preview - ${report.title}`}
              src={pdfUrl}
              className="h-full w-full"
            />
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/40 px-6 py-12 text-center">
            <FileText className="mb-3 h-10 w-10 text-muted-foreground" />
            <p className="text-sm font-semibold text-foreground">
              Live PDF file not yet generated on backend
            </p>
            <p className="mt-1 max-w-md text-xs text-muted-foreground">
              {report.executive_summary ||
                "Trigger PDF generation from the session detail view when the PostgreSQL & ReportLab backend is connected."}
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
