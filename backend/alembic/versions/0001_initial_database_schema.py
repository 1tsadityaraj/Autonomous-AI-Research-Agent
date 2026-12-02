"""initial_database_schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

jsonb_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "research_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("research_query", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("research_depth", sa.String(length=32), nullable=False, server_default="standard"),
        sa.Column("total_tasks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_tasks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('pending', 'planning', 'researching', 'analyzing', 'verifying', "
            "'awaiting_approval', 'completed', 'failed', 'cancelled')",
            name="ck_research_sessions_status",
        ),
    )
    op.create_index("ix_research_sessions_status", "research_sessions", ["status"])
    op.create_index("ix_research_sessions_created_at", "research_sessions", ["created_at"])

    op.create_table(
        "research_tasks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("task_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("assigned_agent", sa.String(length=64), nullable=False, server_default="web_researcher"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_research_tasks_session_id", "research_tasks", ["session_id"])

    op.create_table(
        "agent_executions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_tasks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("agent_name", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="running"),
        sa.Column("input_data", jsonb_type, nullable=False),
        sa.Column("output_data", jsonb_type, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("execution_time", sa.Float(), nullable=True),
        sa.Column("tokens_used", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_agent_executions_session_id", "agent_executions", ["session_id"])
    op.create_index("ix_agent_executions_agent_name", "agent_executions", ["agent_name"])

    op.create_table(
        "research_sources",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("domain", sa.String(length=255), nullable=False),
        sa.Column("snippet", sa.Text(), nullable=True),
        sa.Column("extracted_content", sa.Text(), nullable=True),
        sa.Column("published_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="web"),
        sa.Column("credibility_status", sa.String(length=32), nullable=False, server_default="unassessed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("session_id", "url", name="uq_research_sources_session_url"),
    )
    op.create_index("ix_research_sources_session_id", "research_sources", ["session_id"])

    op.create_table(
        "research_findings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "task_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_tasks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("finding_text", sa.Text(), nullable=False),
        sa.Column("topic", sa.String(length=200), nullable=False),
        sa.Column("relevance_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_research_findings_session_id", "research_findings", ["session_id"])

    op.create_table(
        "verified_claims",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="unverified"),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("supporting_sources", jsonb_type, nullable=False),
        sa.Column("contradicting_sources", jsonb_type, nullable=False),
        sa.Column("verification_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "verification_status IN ('supported', 'partially_supported', 'contradicted', "
            "'insufficient_evidence', 'unverified')",
            name="ck_verified_claims_status",
        ),
    )
    op.create_index("ix_verified_claims_session_id", "verified_claims", ["session_id"])

    op.create_table(
        "research_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("executive_summary", sa.Text(), nullable=False),
        sa.Column("report_content", jsonb_type, nullable=False),
        sa.Column("pdf_path", sa.String(length=500), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("session_id", "version", name="uq_research_reports_session_version"),
    )
    op.create_index("ix_research_reports_session_id", "research_reports", ["session_id"])

    op.create_table(
        "human_reviews",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "report_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("reviewer_comments", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "decision IN ('approved', 'rejected', 'revision_requested')",
            name="ck_human_reviews_decision",
        ),
    )
    op.create_index("ix_human_reviews_session_id", "human_reviews", ["session_id"])
    op.create_index("ix_human_reviews_report_id", "human_reviews", ["report_id"])


def downgrade() -> None:
    op.drop_index("ix_human_reviews_report_id", table_name="human_reviews")
    op.drop_index("ix_human_reviews_session_id", table_name="human_reviews")
    op.drop_table("human_reviews")

    op.drop_index("ix_research_reports_session_id", table_name="research_reports")
    op.drop_table("research_reports")

    op.drop_index("ix_verified_claims_session_id", table_name="verified_claims")
    op.drop_table("verified_claims")

    op.drop_index("ix_research_findings_session_id", table_name="research_findings")
    op.drop_table("research_findings")

    op.drop_index("ix_research_sources_session_id", table_name="research_sources")
    op.drop_table("research_sources")

    op.drop_index("ix_agent_executions_agent_name", table_name="agent_executions")
    op.drop_index("ix_agent_executions_session_id", table_name="agent_executions")
    op.drop_table("agent_executions")

    op.drop_index("ix_research_tasks_session_id", table_name="research_tasks")
    op.drop_table("research_tasks")

    op.drop_index("ix_research_sessions_created_at", table_name="research_sessions")
    op.drop_index("ix_research_sessions_status", table_name="research_sessions")
    op.drop_table("research_sessions")
