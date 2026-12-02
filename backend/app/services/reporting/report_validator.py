"""Validation checks for report completeness, citation integrity, and PDF files."""

from pathlib import Path

from app.services.reporting.exceptions import ReportValidationError
from app.services.reporting.schemas import ReportDocumentSchema


class ReportValidator:
    """Validates structured report documents and generated PDF artifacts."""

    @staticmethod
    def validate_report_document(report: ReportDocumentSchema) -> None:
        """Ensure required sections, citation mappings, metrics, and non-approved status are valid."""
        if report.status == "approved":
            raise ReportValidationError(
                "Reports cannot be marked 'approved' during generation; human review is required."
            )
        if not report.title.strip():
            raise ReportValidationError("Report title must not be empty.")
        if not report.executive_summary.strip():
            raise ReportValidationError("Executive summary must not be empty.")
        if not report.methodology:
            raise ReportValidationError("Research methodology section is required.")
        if not report.conclusion.strip():
            raise ReportValidationError("Conclusion section must not be empty.")
        if not report.topic_groups and not report.verified_claims_overview:
            raise ReportValidationError(
                "Cannot generate a research report without findings or audited claims."
            )

        valid_citation_numbers = {ref.citation_number for ref in report.references}
        for group in report.topic_groups:
            for item in group.findings:
                for num in item.citation_numbers:
                    if num not in valid_citation_numbers:
                        raise ReportValidationError(
                            f"Finding cites missing citation number [{num}]."
                        )
        for comp in report.comparative_analysis:
            for num in comp.citation_numbers:
                if num not in valid_citation_numbers:
                    raise ReportValidationError(
                        f"Comparative analysis cites missing citation number [{num}]."
                    )
        for conflict in report.conflicting_information:
            for num in [*conflict.supporting_citations, *conflict.contradicting_citations]:
                if num not in valid_citation_numbers:
                    raise ReportValidationError(
                        f"Conflict item cites missing citation number [{num}]."
                    )

        m = report.verification_metrics
        sum_counts = (
            m.supported_claims
            + m.partially_supported_claims
            + m.contradicted_claims
            + m.insufficient_evidence_claims
            + m.unverified_claims
        )
        if sum_counts != m.total_claims_extracted:
            raise ReportValidationError(
                "Verification summary counts do not match total_claims_extracted."
            )

    @staticmethod
    def validate_pdf_artifact(file_path: Path, pdf_bytes: bytes) -> None:
        """Verify generated PDF byte integrity and on-disk file persistence."""
        if not pdf_bytes or len(pdf_bytes) < 500:
            raise ReportValidationError("Generated PDF output is unexpectedly empty or truncated.")
        if not pdf_bytes.startswith(b"%PDF-"):
            raise ReportValidationError("Generated file does not have a valid PDF header.")
        if b"%%EOF" not in pdf_bytes[-256:]:
            raise ReportValidationError("Generated PDF is missing EOF trailer marker.")
        if not file_path.exists() or not file_path.is_file():
            raise ReportValidationError("Persisted PDF artifact does not exist on storage disk.")
        if file_path.stat().st_size != len(pdf_bytes):
            raise ReportValidationError("Stored PDF file size mismatch.")
