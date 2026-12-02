"""ReportLab Platypus academic PDF generator and versioned report storage."""

from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    NextPageTemplate,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

from app.core.config import Settings, get_settings
from app.services.reporting.chart_generator import ChartGenerator
from app.services.reporting.exceptions import ReportGenerationError, ReportNotFoundError
from app.services.reporting.report_templates import (
    ACCENT,
    BORDER,
    NAVY,
    SURFACE,
    AcademicDocTemplate,
    build_academic_styles,
)
from app.services.reporting.report_validator import ReportValidator
from app.services.reporting.schemas import ReportDocumentSchema


def _safe(text: Any) -> str:
    """Escape XML entities and preserve line breaks safely for ReportLab Paragraphs."""
    cleaned = "".join(ch for ch in str(text or "") if ch >= " " or ch in "\n\t")
    return escape(cleaned).replace("\n", "<br/>")


def _safe_href(url: str) -> str:
    return escape(url.strip(), {'"': "&quot;"})


class LocalReportStorage:
    """Environment-configured local filesystem storage (abstracted for future S3/cloud backend)."""

    def __init__(self, settings: Settings | None = None) -> None:
        cfg = settings or get_settings()
        self._root = cfg.report_storage_dir.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def save_pdf(self, *, session_id: str, version: int, pdf_bytes: bytes) -> tuple[str, Path]:
        """Atomically persist PDF under a unique versioned filename; return `(relative_path, abs_path)`."""
        session_dir = (self._root / session_id).resolve()
        if not str(session_dir).startswith(str(self._root)):
            raise ReportGenerationError("Invalid session storage directory.")
        session_dir.mkdir(parents=True, exist_ok=True)

        unique_suffix = uuid4().hex[:8]
        filename = f"report_v{version}_{unique_suffix}.pdf"
        target = session_dir / filename
        tmp = session_dir / f".{filename}.tmp"
        tmp.write_bytes(pdf_bytes)
        tmp.replace(target)
        return f"{session_id}/{filename}", target

    def resolve_safe_path(self, relative_path: str) -> Path:
        """Resolve a stored relative path safely inside the storage root."""
        resolved = (self._root / relative_path).resolve()
        if not str(resolved).startswith(str(self._root)):
            raise ReportNotFoundError("Invalid report storage path.")
        if not resolved.exists() or not resolved.is_file():
            raise ReportNotFoundError("Report PDF file not found on storage.")
        return resolved


class PDFGenerator:
    """Compiles a validated ReportDocumentSchema into a styled multi-page academic PDF."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        storage: LocalReportStorage | None = None,
        chart_generator: ChartGenerator | None = None,
        validator: ReportValidator | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._storage = storage or LocalReportStorage(self._settings)
        self._charts = chart_generator or ChartGenerator(dpi=self._settings.report_chart_dpi)
        self._validator = validator or ReportValidator()

    def render_pdf_bytes(self, report: ReportDocumentSchema) -> bytes:
        """Render a ReportDocumentSchema into PDF bytes via multi-pass Platypus build."""
        self._validator.validate_report_document(report)
        styles = build_academic_styles()
        buffer = BytesIO()

        doc = AcademicDocTemplate(
            buffer,
            report_title=report.title,
            status_label=report.status.replace("_", " ").title(),
            title=report.title,
            author=report.branding,
        )

        story: list[Any] = []

        # --- A. Cover Page ---
        story.append(Spacer(1, 0.7 * inch))
        story.append(Paragraph(_safe(report.branding.upper()), styles["CoverBranding"]))
        story.append(Paragraph(_safe(report.title), styles["CoverTitle"]))
        story.append(Paragraph(_safe(report.subtitle), styles["CoverSubtitle"]))
        story.append(HRFlowable(width="100%", thickness=1.5, color=ACCENT, spaceAfter=18))

        cover_meta = [
            [
                Paragraph("<b>Research Objective</b>", styles["AcademicTableCell"]),
                Paragraph(_safe(report.research_query), styles["AcademicTableCell"]),
            ],
            [
                Paragraph("<b>Session ID</b>", styles["AcademicTableCell"]),
                Paragraph(_safe(str(report.session_id)), styles["AcademicTableCell"]),
            ],
            [
                Paragraph("<b>Version & Status</b>", styles["AcademicTableCell"]),
                Paragraph(
                    f"Version {report.version} ({_safe(report.status.replace('_', ' ').title())})",
                    styles["AcademicTableCell"],
                ),
            ],
            [
                Paragraph("<b>Research Depth</b>", styles["AcademicTableCell"]),
                Paragraph(_safe(report.research_depth.title()), styles["AcademicTableCell"]),
            ],
            [
                Paragraph("<b>Generated Date</b>", styles["AcademicTableCell"]),
                Paragraph(
                    report.generated_at.strftime("%Y-%m-%d %H:%M UTC"),
                    styles["AcademicTableCell"],
                ),
            ],
            [
                Paragraph("<b>Evidence Summary</b>", styles["AcademicTableCell"]),
                Paragraph(
                    f"{len(report.references)} source(s) | "
                    f"{report.verification_metrics.total_claims_extracted} audited claim(s) | "
                    f"{report.verification_metrics.citation_coverage_percentage:.1f}% citation coverage",
                    styles["AcademicTableCell"],
                ),
            ],
        ]
        meta_table = Table(cover_meta, colWidths=[1.8 * inch, 5.0 * inch])
        meta_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), SURFACE),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(meta_table)
        story.append(NextPageTemplate("Body"))
        story.append(PageBreak())

        # --- B. Table of Contents ---
        story.append(Paragraph("Table of Contents", styles["CoverTitle"]))
        story.append(HRFlowable(width="100%", thickness=1, color=BORDER, spaceAfter=10))
        toc = TableOfContents()
        toc.levelStyles = [styles["TOCHeading1"], styles["TOCHeading2"]]
        toc.dotsMinLevel = 0
        story.append(toc)
        story.append(PageBreak())

        # --- C. Executive Summary ---
        story.append(Paragraph("1. Executive Summary", styles["AcademicH1"]))
        story.append(
            Paragraph(f"<b>Research Objective:</b> {_safe(report.research_query)}", styles["AcademicBody"])
        )
        story.append(Paragraph(_safe(report.executive_summary), styles["AcademicBody"]))
        if report.key_conclusions:
            story.append(Paragraph("Key Takeaways", styles["AcademicH2"]))
            for item in report.key_conclusions:
                story.append(Paragraph(f"• {_safe(item)}", styles["AcademicBullet"]))
        if report.limitations_and_gaps:
            story.append(Paragraph("Primary Caveats", styles["AcademicH2"]))
            for lim in report.limitations_and_gaps[:3]:
                story.append(Paragraph(f"• {_safe(lim)}", styles["AcademicBullet"]))

        # --- D. Research Methodology ---
        story.append(Paragraph("2. Research Methodology", styles["AcademicH1"]))
        for label, key in [
            ("Research Approach", "research_approach"),
            ("Search Methodology", "search_methodology"),
            ("Source Collection", "source_collection"),
            ("Verification Methodology", "verification_methodology"),
            ("Methodological Limitations", "limitations"),
        ]:
            val = report.methodology.get(key)
            if val:
                story.append(Paragraph(f"<b>{label}:</b> {_safe(val)}", styles["AcademicBody"]))

        # --- E. Background and Context ---
        story.append(Paragraph("3. Background and Context", styles["AcademicH1"]))
        story.append(Paragraph(_safe(report.background_and_context), styles["AcademicBody"]))

        # --- F. Detailed Research Findings ---
        story.append(Paragraph("4. Detailed Research Findings", styles["AcademicH1"]))
        if report.topic_groups:
            for idx, group in enumerate(report.topic_groups, start=1):
                story.append(Paragraph(f"4.{idx} {_safe(group.topic)}", styles["AcademicH2"]))
                if group.synthesis:
                    story.append(Paragraph(_safe(group.synthesis), styles["AcademicBody"]))
                for finding in group.findings:
                    cite_str = f" <b>{_safe(finding.inline_citations)}</b>" if finding.inline_citations else ""
                    story.append(
                        Paragraph(
                            f"• {_safe(finding.finding_text)}{cite_str}",
                            styles["AcademicBullet"],
                        )
                    )
        else:
            story.append(
                Paragraph("No topic-level findings were extracted for this session.", styles["AcademicBody"])
            )

        topic_chart = self._charts.generate_topic_coverage_chart(report)
        if topic_chart:
            story.append(Spacer(1, 6))
            story.append(Image(BytesIO(topic_chart), width=5.8 * inch, height=2.25 * inch))
            story.append(Paragraph("Figure 1: Extracted research findings distribution by subtopic.", styles["AcademicCaption"]))

        # --- G. Comparative Analysis (when relevant) ---
        if report.comparative_analysis:
            story.append(Paragraph("5. Comparative Analysis", styles["AcademicH1"]))
            comp_rows = [
                [
                    Paragraph("Dimension", styles["AcademicTableHeader"]),
                    Paragraph("Comparative Summary", styles["AcademicTableHeader"]),
                    Paragraph("Citations", styles["AcademicTableHeader"]),
                ]
            ]
            for row in report.comparative_analysis:
                detail = row.comparison_summary
                if row.advantages_and_limitations:
                    detail = f"{detail}\n{row.advantages_and_limitations}"
                comp_rows.append(
                    [
                        Paragraph(_safe(row.dimension), styles["AcademicTableCell"]),
                        Paragraph(_safe(detail), styles["AcademicTableCell"]),
                        Paragraph(_safe(row.inline_citations or "—"), styles["AcademicTableCell"]),
                    ]
                )
            comp_table = Table(
                comp_rows,
                colWidths=[1.6 * inch, 4.3 * inch, 0.9 * inch],
                repeatRows=1,
            )
            comp_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE]),
                        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(comp_table)
            story.append(Spacer(1, 8))

        # --- H. Conflicting Information ---
        story.append(Paragraph("6. Conflicting Information", styles["AcademicH1"]))
        if report.conflicting_information:
            for conflict in report.conflicting_information:
                sup_cites = ", ".join(f"[{n}]" for n in conflict.supporting_citations) or "None"
                con_cites = ", ".join(f"[{n}]" for n in conflict.contradicting_citations) or "None"
                story.append(
                    Paragraph(
                        f"<b>Disputed Point:</b> {_safe(conflict.claim_or_topic)}<br/>"
                        f"<b>Summary:</b> {_safe(conflict.disagreement_summary)}<br/>"
                        f"<b>Supporting Sources:</b> {_safe(sup_cites)} | "
                        f"<b>Contradicting Sources:</b> {_safe(con_cites)}<br/>"
                        f"<b>Assessment:</b> {_safe(conflict.reason_for_difference)}",
                        styles["AcademicBody"],
                    )
                )
        else:
            story.append(
                Paragraph(
                    "No material contradictions were detected across the collected sources.",
                    styles["AcademicBody"],
                )
            )

        # --- I. Claim Verification Summary ---
        story.append(Paragraph("7. Claim Verification Summary", styles["AcademicH1"]))
        m = report.verification_metrics
        metrics_rows = [
            [
                Paragraph("Metric", styles["AcademicTableHeader"]),
                Paragraph("Value", styles["AcademicTableHeader"]),
            ],
            [Paragraph("Total Claims Extracted", styles["AcademicTableCell"]), Paragraph(str(m.total_claims_extracted), styles["AcademicTableCell"])],
            [Paragraph("Supported Claims", styles["AcademicTableCell"]), Paragraph(str(m.supported_claims), styles["AcademicTableCell"])],
            [Paragraph("Partially Supported Claims", styles["AcademicTableCell"]), Paragraph(str(m.partially_supported_claims), styles["AcademicTableCell"])],
            [Paragraph("Contradicted Claims", styles["AcademicTableCell"]), Paragraph(str(m.contradicted_claims), styles["AcademicTableCell"])],
            [Paragraph("Insufficient-Evidence Claims", styles["AcademicTableCell"]), Paragraph(str(m.insufficient_evidence_claims), styles["AcademicTableCell"])],
            [Paragraph("Unverified Claims", styles["AcademicTableCell"]), Paragraph(str(m.unverified_claims), styles["AcademicTableCell"])],
            [Paragraph("Independent Source Count", styles["AcademicTableCell"]), Paragraph(str(m.independent_source_count), styles["AcademicTableCell"])],
            [Paragraph("Citation Coverage", styles["AcademicTableCell"]), Paragraph(f"{m.citation_coverage_percentage:.1f}%", styles["AcademicTableCell"])],
        ]
        metrics_table = Table(metrics_rows, colWidths=[4.2 * inch, 2.6 * inch], repeatRows=1)
        metrics_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE]),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(metrics_table)
        story.append(Spacer(1, 8))

        ver_chart = self._charts.generate_verification_chart(report)
        if ver_chart:
            story.append(Image(BytesIO(ver_chart), width=5.8 * inch, height=2.45 * inch))
            story.append(Paragraph("Figure 2: Distribution of claim verification outcomes.", styles["AcademicCaption"]))

        if report.verified_claims_overview:
            story.append(Paragraph("7.1 Audited Claims Detail", styles["AcademicH2"]))
            claim_rows = [
                [
                    Paragraph("Claim", styles["AcademicTableHeader"]),
                    Paragraph("Status", styles["AcademicTableHeader"]),
                    Paragraph("Indep.", styles["AcademicTableHeader"]),
                    Paragraph("Citations", styles["AcademicTableHeader"]),
                ]
            ]
            for cl in report.verified_claims_overview:
                status_str = str(cl.get("verification_status", "")).replace("_", " ").title()
                claim_rows.append(
                    [
                        Paragraph(_safe(cl.get("claim_text", "")), styles["AcademicTableCell"]),
                        Paragraph(_safe(status_str), styles["AcademicTableCell"]),
                        Paragraph(str(cl.get("independent_source_count", 0)), styles["AcademicTableCell"]),
                        Paragraph(_safe(cl.get("citations") or "—"), styles["AcademicTableCell"]),
                    ]
                )
            claim_table = Table(
                claim_rows,
                colWidths=[3.7 * inch, 1.4 * inch, 0.7 * inch, 1.0 * inch],
                repeatRows=1,
            )
            claim_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SURFACE]),
                        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.append(claim_table)
            story.append(Spacer(1, 8))

        # --- J. Limitations and Knowledge Gaps ---
        story.append(Paragraph("8. Limitations and Knowledge Gaps", styles["AcademicH1"]))
        if report.limitations_and_gaps:
            for gap in report.limitations_and_gaps:
                story.append(Paragraph(f"• {_safe(gap)}", styles["AcademicBullet"]))
        else:
            story.append(
                Paragraph("No critical unresolved knowledge gaps were recorded.", styles["AcademicBody"])
            )

        # --- K. Conclusion ---
        story.append(Paragraph("9. Conclusion", styles["AcademicH1"]))
        story.append(Paragraph(_safe(report.conclusion), styles["AcademicBody"]))

        # --- L. References ---
        story.append(Paragraph("10. References", styles["AcademicH1"]))
        domain_chart = self._charts.generate_domain_distribution_chart(report)
        if domain_chart:
            story.append(Image(BytesIO(domain_chart), width=5.8 * inch, height=2.45 * inch))
            story.append(Paragraph("Figure 3: Collected sources distribution across domains.", styles["AcademicCaption"]))

        if report.references:
            for ref in report.references:
                meta_parts = [_safe(ref.title)]
                if ref.publisher:
                    meta_parts.append(_safe(ref.publisher))
                if ref.published_date is not None:
                    meta_parts.append(ref.published_date.strftime("%Y-%m-%d"))
                href = _safe_href(ref.url)
                url_link = f'<link href="{href}" color="#1D4ED8"><u>{_safe(ref.url)}</u></link>'
                meta_parts.append(url_link)
                story.append(
                    Paragraph(
                        f"<b>[{ref.citation_number}]</b> " + " — ".join(meta_parts),
                        styles["AcademicReference"],
                    )
                )
        else:
            story.append(Paragraph("No external sources collected.", styles["AcademicBody"]))

        try:
            doc.multiBuild(story)
        except Exception as exc:
            raise ReportGenerationError(f"Failed to compile PDF report: {exc}") from exc

        return buffer.getvalue()

    def generate_and_store(self, report: ReportDocumentSchema) -> tuple[str, Path, bytes]:
        """Render, validate, and store a versioned PDF artifact on disk."""
        pdf_bytes = self.render_pdf_bytes(report)
        rel_path, abs_path = self._storage.save_pdf(
            session_id=str(report.session_id),
            version=report.version,
            pdf_bytes=pdf_bytes,
        )
        self._validator.validate_pdf_artifact(abs_path, pdf_bytes)
        return rel_path, abs_path, pdf_bytes
