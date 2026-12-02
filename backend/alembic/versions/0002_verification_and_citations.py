"""add_verification_indicators_and_citations

Revision ID: 0002_verification_citations
Revises: 0001_initial_schema
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_verification_citations"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

jsonb_type = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.add_column("research_sources", sa.Column("citation_number", sa.Integer(), nullable=True))
    op.add_column("research_sources", sa.Column("publisher", sa.String(length=255), nullable=True))
    op.add_column("research_sources", sa.Column("author", sa.String(length=255), nullable=True))
    op.add_column(
        "research_sources",
        sa.Column("is_accessible", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column("research_sources", sa.Column("evaluation_notes", sa.Text(), nullable=True))
    op.add_column(
        "research_sources",
        sa.Column(
            "evaluation_indicators",
            jsonb_type,
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "research_sources",
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column(
        "verified_claims",
        sa.Column(
            "finding_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("research_findings.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "verified_claims",
        sa.Column("independent_source_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "verified_claims",
        sa.Column("evaluation_round", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "verified_claims",
        sa.Column("is_latest", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column(
        "verified_claims",
        sa.Column(
            "evaluated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_column("verified_claims", "evaluated_at")
    op.drop_column("verified_claims", "is_latest")
    op.drop_column("verified_claims", "evaluation_round")
    op.drop_column("verified_claims", "independent_source_count")
    op.drop_column("verified_claims", "finding_id")

    op.drop_column("research_sources", "evaluated_at")
    op.drop_column("research_sources", "evaluation_indicators")
    op.drop_column("research_sources", "evaluation_notes")
    op.drop_column("research_sources", "is_accessible")
    op.drop_column("research_sources", "author")
    op.drop_column("research_sources", "publisher")
    op.drop_column("research_sources", "citation_number")
