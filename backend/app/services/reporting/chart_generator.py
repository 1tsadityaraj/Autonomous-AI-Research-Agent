"""Headless Matplotlib chart generator for research verification and source distribution charts."""

from io import BytesIO

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from app.services.reporting.schemas import ReportDocumentSchema


class ChartGenerator:
    """Generates clean, high-DPI PNG charts strictly from real session metrics."""

    def __init__(self, dpi: int = 160) -> None:
        self._dpi = dpi

    def generate_verification_chart(self, report: ReportDocumentSchema) -> bytes | None:
        """Render a horizontal bar chart of claim verification statuses if >= 1 claim exists."""
        m = report.verification_metrics
        if m.total_claims_extracted <= 0:
            return None

        labels = [
            "Supported",
            "Partially Supported",
            "Contradicted",
            "Insufficient Evidence",
            "Unverified",
        ]
        values = [
            m.supported_claims,
            m.partially_supported_claims,
            m.contradicted_claims,
            m.insufficient_evidence_claims,
            m.unverified_claims,
        ]
        palette = ["#059669", "#D97706", "#DC2626", "#64748B", "#94A3B8"]

        fig, ax = plt.subplots(figsize=(6.4, 2.7), dpi=self._dpi)
        bars = ax.barh(labels[::-1], values[::-1], color=palette[::-1], height=0.55)
        ax.set_title("Claim Verification Distribution", fontsize=11, fontweight="bold", color="#0F172A", pad=10)
        ax.set_xlabel("Number of Claims", fontsize=9, color="#475569")
        ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
        ax.set_xlim(0, max(max(values) + 1, 2))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="x", linestyle="--", alpha=0.4)

        for bar in bars:
            width = int(bar.get_width())
            ax.text(
                width + 0.1,
                bar.get_y() + bar.get_height() / 2,
                str(width),
                va="center",
                fontsize=8.5,
                color="#0F172A",
            )

        fig.tight_layout()
        buf = BytesIO()
        fig.savefig(buf, format="png", dpi=self._dpi)
        plt.close(fig)
        return buf.getvalue()

    def generate_domain_distribution_chart(self, report: ReportDocumentSchema) -> bytes | None:
        """Render a bar chart of collected sources by domain when >= 2 domains exist."""
        domain_counts = report.source_domain_counts
        if len(domain_counts) < 2:
            return None

        top_items = sorted(domain_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:8]
        domains = [d for d, _ in top_items][::-1]
        counts = [c for _, c in top_items][::-1]

        fig, ax = plt.subplots(figsize=(6.4, 2.7), dpi=self._dpi)
        bars = ax.barh(domains, counts, color="#1D4ED8", height=0.55)
        ax.set_title("Source Distribution by Domain", fontsize=11, fontweight="bold", color="#0F172A", pad=10)
        ax.set_xlabel("Collected Sources", fontsize=9, color="#475569")
        ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
        ax.set_xlim(0, max(max(counts) + 1, 2))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="x", linestyle="--", alpha=0.4)

        for bar in bars:
            width = int(bar.get_width())
            ax.text(
                width + 0.1,
                bar.get_y() + bar.get_height() / 2,
                str(width),
                va="center",
                fontsize=8.5,
                color="#0F172A",
            )

        fig.tight_layout()
        buf = BytesIO()
        fig.savefig(buf, format="png", dpi=self._dpi)
        plt.close(fig)
        return buf.getvalue()

    def generate_topic_coverage_chart(self, report: ReportDocumentSchema) -> bytes | None:
        """Render findings coverage by topic when >= 2 topics exist."""
        groups = [g for g in report.topic_groups if g.findings]
        if len(groups) < 2:
            return None

        topics = [g.topic[:32] for g in groups][:8][::-1]
        counts = [len(g.findings) for g in groups][:8][::-1]

        fig, ax = plt.subplots(figsize=(6.4, 2.5), dpi=self._dpi)
        bars = ax.barh(topics, counts, color="#0284C7", height=0.55)
        ax.set_title("Research Findings by Subtopic", fontsize=11, fontweight="bold", color="#0F172A", pad=10)
        ax.set_xlabel("Extracted Findings", fontsize=9, color="#475569")
        ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
        ax.set_xlim(0, max(max(counts) + 1, 2))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="x", linestyle="--", alpha=0.4)

        for bar in bars:
            width = int(bar.get_width())
            ax.text(
                width + 0.1,
                bar.get_y() + bar.get_height() / 2,
                str(width),
                va="center",
                fontsize=8.5,
                color="#0F172A",
            )

        fig.tight_layout()
        buf = BytesIO()
        fig.savefig(buf, format="png", dpi=self._dpi)
        plt.close(fig)
        return buf.getvalue()
