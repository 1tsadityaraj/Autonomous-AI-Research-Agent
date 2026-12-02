"""Comprehensive tests for ReportBuilder, ChartGenerator, ReportValidator, PDFGenerator, and report APIs."""

from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.db.models import (
    ResearchFinding,
    ResearchReport,
    ResearchSession,
    ResearchSource,
    VerifiedClaim,
)
from app.main import create_app
from app.services.reporting import (
    ChartGenerator,
    LocalReportStorage,
    PDFGenerator,
    ReportBuilder,
    ReportValidationError,
    ReportValidator,
)


@pytest.fixture
def session_factory_fixture(tmp_path: Path) -> Generator[sessionmaker[Session], None, None]:
    db_path = tmp_path / "test_reporting.db"
    test_engine: Engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def _enable_fks(dbapi_conn: object, _: object) -> None:
        cursor = dbapi_conn.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=test_engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    try:
        yield factory
    finally:
        test_engine.dispose()


def _seed_completed_research_session(factory: sessionmaker[Session]) -> UUID:
    with factory() as db:
        session_obj = ResearchSession(
            title="Large Language Model Scaling & Verification",
            research_query="Compare dense and sparse LLM architectures, verify scaling claims, and analyze limitations.",
            status="awaiting_approval",
            research_depth="standard",
            total_tasks=3,
            completed_tasks=3,
        )
        db.add(session_obj)
        db.flush()

        s1 = ResearchSource(
            session_id=session_obj.id,
            citation_number=1,
            title="Sparse Mixture-of-Experts Scaling Study — 2026",
            url="https://arxiv.org/abs/2601.04088",
            domain="arxiv.org",
            publisher="arXiv",
            published_date=datetime(2026, 2, 10, tzinfo=UTC),
            source_type="academic",
            credibility_status="high_evidence",
            is_accessible=True,
            extracted_content="Sparse routing reduces active FLOPs per token by 38% across benchmarks.",
        )
        s2 = ResearchSource(
            session_id=session_obj.id,
            citation_number=2,
            title="Long-Context Verification & Hallucination Analysis",
            url="https://systems-lab.edu/llm-verification",
            domain="systems-lab.edu",
            publisher="Systems Lab",
            published_date=datetime(2026, 3, 5, tzinfo=UTC),
            source_type="academic",
            credibility_status="high_evidence",
            is_accessible=True,
            extracted_content="Verification pipelines reduce unsupported claims, though context length alone does not eliminate errors.",
        )
        db.add_all([s1, s2])
        db.flush()

        findings = [
            ResearchFinding(
                session_id=session_obj.id,
                source_id=s1.id,
                finding_text=f"Sparse MoE routing reduces active FLOPs per token by 38% at matched parameter capacity (finding #{idx}).",
                topic="Architecture Efficiency" if idx < 3 else "Verification & Reliability",
                relevance_score=0.92,
                confidence_score=0.88,
            )
            for idx in range(1, 5)
        ]
        db.add_all(findings)

        claims = [
            VerifiedClaim(
                session_id=session_obj.id,
                claim_text="Sparse MoE lowers active FLOPs per generated token relative to dense models.",
                verification_status="supported",
                confidence_score=0.91,
                supporting_sources=[
                    {"source_id": str(s1.id), "url": s1.url},
                    {"source_id": str(s2.id), "url": s2.url},
                ],
                contradicting_sources=[],
                independent_source_count=2,
                verification_notes="Corroborated by two independent academic sources.",
                is_latest=True,
            ),
            VerifiedClaim(
                session_id=session_obj.id,
                claim_text="Expanding context windows alone eliminates factual hallucinations.",
                verification_status="contradicted",
                confidence_score=0.87,
                supporting_sources=[],
                contradicting_sources=[{"source_id": str(s2.id), "url": s2.url}],
                independent_source_count=0,
                verification_notes="Contradicted by empirical long-context benchmarks.",
                is_latest=True,
            ),
            VerifiedClaim(
                session_id=session_obj.id,
                claim_text="Hardware vendors guarantee zero latency overhead by 2028.",
                verification_status="insufficient_evidence",
                confidence_score=0.2,
                supporting_sources=[],
                contradicting_sources=[],
                independent_source_count=0,
                verification_notes="No collected source establishes future vendor guarantees.",
                is_latest=True,
            ),
        ]
        db.add_all(claims)

        # Seed existing narrative content (reused by ReportBuilder without re-calling Gemini)
        draft_report = ResearchReport(
            session_id=session_obj.id,
            title="Large Language Model Scaling & Verification",
            executive_summary="An evidence-grounded comparison of dense and sparse MoE transformers and claim verification.",
            report_content={
                "research_title": "Large Language Model Scaling & Verification",
                "executive_summary": "Sparse Mixture-of-Experts models cut active per-token compute while factual grounding remains vital.",
                "background_and_context": "Modern LLM deployments balance inference cost, memory capacity, and factual reliability.",
                "topic_wise_analysis": [
                    {
                        "topic": "Architecture Efficiency",
                        "summary": "MoE architectures decouple total parameter count from per-token FLOPs.",
                        "cited_source_ids": [str(s1.id)],
                    },
                    {
                        "topic": "Verification & Reliability",
                        "summary": "Automated evidence matching catches unsupported assertions before publication.",
                        "cited_source_ids": [str(s2.id)],
                    },
                ],
                "comparison_of_findings": [
                    {
                        "dimension": "Per-Token Inference Compute",
                        "comparison_summary": "Sparse MoE uses fewer active FLOPs per token than dense models.",
                        "advantages_and_limitations": "Advantage: lower compute; Limitation: higher memory footprint.",
                        "cited_source_ids": [str(s1.id), str(s2.id)],
                    }
                ],
                "limitations": ["Long-tail enterprise deployment telemetry remains sparse."],
                "conclusion": "Combining sparse routing with rigorous claim verification produces reliable, cost-effective systems.",
            },
            version=1,
            status="awaiting_approval",
        )
        db.add(draft_report)
        db.commit()
        return session_obj.id


def test_report_builder_charts_validator_and_multipage_pdf(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    session_id = _seed_completed_research_session(session_factory_fixture)
    cfg = Settings(app_env="test", report_storage_dir=tmp_path / "reports")

    with session_factory_fixture() as db:
        doc = ReportBuilder().build_from_session(db, session_id, version=2, status="draft")

    assert doc.version == 2
    assert doc.verification_metrics.total_claims_extracted == 3
    assert doc.verification_metrics.supported_claims == 1
    assert doc.verification_metrics.contradicted_claims == 1
    assert doc.verification_metrics.insufficient_evidence_claims == 1
    assert len(doc.references) == 2
    assert len(doc.conflicting_information) == 1
    assert len(doc.comparative_analysis) == 1

    # Charts generate valid PNG images when real data exists
    charts = ChartGenerator(dpi=120)
    ver_png = charts.generate_verification_chart(doc)
    dom_png = charts.generate_domain_distribution_chart(doc)
    top_png = charts.generate_topic_coverage_chart(doc)
    assert ver_png is not None and ver_png.startswith(b"\x89PNG")
    assert dom_png is not None and dom_png.startswith(b"\x89PNG")
    assert top_png is not None and top_png.startswith(b"\x89PNG")

    # Render & store PDF
    storage = LocalReportStorage(cfg)
    generator = PDFGenerator(cfg, storage=storage)
    rel_path, abs_path, pdf_bytes = generator.generate_and_store(doc)

    assert pdf_bytes.startswith(b"%PDF-")
    assert b"%%EOF" in pdf_bytes[-256:]
    assert abs_path.exists()
    # Multi-page PDF with TOC, Cover, Body, and Hyperlinked URI annotations
    assert pdf_bytes.count(b"/Type /Page") >= 3
    assert b"/URI (https://arxiv.org/abs/2601.04088)" in pdf_bytes
    assert rel_path.startswith(f"{session_id}/report_v2_")


def test_report_validator_blocks_missing_citations_and_auto_approval(
    session_factory_fixture: sessionmaker[Session],
) -> None:
    session_id = _seed_completed_research_session(session_factory_fixture)
    with session_factory_fixture() as db:
        doc = ReportBuilder().build_from_session(db, session_id, status="draft")

    validator = ReportValidator()
    validator.validate_report_document(doc)

    # Cannot label report approved during generation
    bad_status_doc = doc.model_copy(update={"status": "approved"})
    with pytest.raises(ReportValidationError, match="approved"):
        validator.validate_report_document(bad_status_doc)

    # Missing citation reference caught cleanly
    doc.comparative_analysis[0].citation_numbers.append(999)
    with pytest.raises(ReportValidationError, match="999"):
        validator.validate_report_document(doc)


def test_report_api_generate_versioning_metadata_history_and_download(
    session_factory_fixture: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    session_id = _seed_completed_research_session(session_factory_fixture)
    cfg = Settings(app_env="test", report_storage_dir=tmp_path / "reports")
    test_app = create_app(cfg, session_factory_override=session_factory_fixture)

    with TestClient(test_app) as client:
        # Generate v2 draft PDF (v1 was seeded)
        gen1 = client.post(f"/api/v1/reports/{session_id}/generate")
        assert gen1.status_code == 201
        r1 = gen1.json()
        assert r1["version"] == 2
        assert r1["status"] == "draft"
        assert r1["pdf_available"] is True
        assert "pdf_path" not in r1  # Never expose raw filesystem path

        # Generate v3 -> preserves v2 without overwriting
        gen2 = client.post(f"/api/v1/reports/{session_id}/generate")
        assert gen2.status_code == 201
        r2 = gen2.json()
        assert r2["version"] == 3
        assert r2["id"] != r1["id"]

        # Retrieve report metadata
        meta_res = client.get(f"/api/v1/reports/{r2['id']}")
        assert meta_res.status_code == 200
        assert meta_res.json()["version"] == 3

        # Retrieve history
        hist_res = client.get(f"/api/v1/reports/{session_id}/history")
        assert hist_res.status_code == 200
        assert hist_res.json()["total_versions"] == 3
        assert [item["version"] for item in hist_res.json()["reports"]] == [3, 2, 1]

        # Download PDF with matching session check
        dl_res = client.get(f"/api/v1/reports/{r2['id']}/download?session_id={session_id}")
        assert dl_res.status_code == 200
        assert dl_res.headers["content-type"] == "application/pdf"
        assert dl_res.content.startswith(b"%PDF-")

        # Wrong session_id blocked cleanly
        wrong_dl = client.get(f"/api/v1/reports/{r2['id']}/download?session_id={uuid4()}")
        assert wrong_dl.status_code == 403

        # Missing report returns 404
        assert client.get(f"/api/v1/reports/{uuid4()}").status_code == 404
