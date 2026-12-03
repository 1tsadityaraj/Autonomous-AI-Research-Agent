"""Efficient SQLAlchemy aggregate analytics service across research sessions, verification, and agents."""

from collections import defaultdict

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.base import SessionStatus, VerificationStatus
from app.db.models import AgentExecution, ResearchSession, ResearchSource, VerifiedClaim
from app.services.research.session_query_service import ACTIVE_STATUS_VALUES


class AnalyticsKpis(BaseModel):
    """Top-level platform metrics computed from persisted database records."""

    total_sessions: int = 0
    completed_sessions: int = 0
    failed_sessions: int = 0
    active_sessions: int = 0
    awaiting_approval_sessions: int = 0
    completion_rate: float = 0.0
    failure_rate: float = 0.0
    total_sources_collected: int = 0
    average_sources_per_session: float = 0.0
    total_verified_claims: int = 0
    average_verification_coverage: float = 0.0
    average_execution_seconds: float | None = None


class StatusCountItem(BaseModel):
    """Session count per workflow status."""

    status: str
    count: int


class VerificationCountItem(BaseModel):
    """Claim count per verification status."""

    verification_status: str
    count: int


class CredibilityCountItem(BaseModel):
    """Source count per credibility rating."""

    credibility_status: str
    count: int


class AgentPerformanceItem(BaseModel):
    """Execution stats per specialized workflow agent."""

    agent_name: str
    executions_count: int
    failed_count: int
    avg_seconds: float


class ActivityPoint(BaseModel):
    """Chronological daily session and claim verification totals."""

    day: str
    sessions: int
    verified_claims: int


class AnalyticsSummaryResponse(BaseModel):
    """Complete platform analytics response for Recharts dashboards."""

    kpis: AnalyticsKpis
    status_distribution: list[StatusCountItem] = Field(default_factory=list)
    verification_distribution: list[VerificationCountItem] = Field(default_factory=list)
    credibility_breakdown: list[CredibilityCountItem] = Field(default_factory=list)
    agent_performance: list[AgentPerformanceItem] = Field(default_factory=list)
    activity_timeline: list[ActivityPoint] = Field(default_factory=list)


class AnalyticsService:
    """Computes aggregated metrics using grouped SQL queries without loading full table text blobs."""

    @staticmethod
    def get_summary(db: Session) -> AnalyticsSummaryResponse:
        status_rows = db.execute(
            select(ResearchSession.status, func.count()).group_by(ResearchSession.status)
        ).all()
        status_counts = {str(st): int(cnt) for st, cnt in status_rows}
        total_sessions = sum(status_counts.values())
        completed_sessions = status_counts.get(SessionStatus.COMPLETED.value, 0)
        failed_sessions = status_counts.get(SessionStatus.FAILED.value, 0)
        awaiting_approval = status_counts.get(SessionStatus.AWAITING_APPROVAL.value, 0)
        active_sessions = sum(
            cnt for st, cnt in status_counts.items() if st in ACTIVE_STATUS_VALUES
        )

        completion_rate = (
            round((completed_sessions / total_sessions) * 100.0, 1) if total_sessions > 0 else 0.0
        )
        failure_rate = (
            round((failed_sessions / total_sessions) * 100.0, 1) if total_sessions > 0 else 0.0
        )

        total_sources = int(db.execute(select(func.count()).select_from(ResearchSource)).scalar_one())
        avg_sources = (
            round(total_sources / total_sessions, 1) if total_sessions > 0 else 0.0
        )

        credibility_rows = db.execute(
            select(ResearchSource.credibility_status, func.count()).group_by(
                ResearchSource.credibility_status
            )
        ).all()
        credibility_breakdown = [
            CredibilityCountItem(credibility_status=str(tier), count=int(cnt))
            for tier, cnt in credibility_rows
        ]

        verification_rows = db.execute(
            select(VerifiedClaim.verification_status, func.count())
            .where(VerifiedClaim.is_latest.is_(True))
            .group_by(VerifiedClaim.verification_status)
        ).all()
        ver_map = {str(st): int(cnt) for st, cnt in verification_rows}
        total_claims = sum(ver_map.values())
        supported_or_partial = ver_map.get(VerificationStatus.SUPPORTED.value, 0) + ver_map.get(
            VerificationStatus.PARTIALLY_SUPPORTED.value, 0
        )
        avg_coverage = (
            round((supported_or_partial / total_claims) * 100.0, 1) if total_claims > 0 else 0.0
        )

        verification_distribution = [
            VerificationCountItem(verification_status=st.value, count=ver_map.get(st.value, 0))
            for st in VerificationStatus
        ]

        agent_rows = db.execute(
            select(
                AgentExecution.agent_name,
                func.count(),
                func.avg(AgentExecution.execution_time),
            ).group_by(AgentExecution.agent_name)
        ).all()
        failed_by_agent = {
            str(agent_name): int(cnt)
            for agent_name, cnt in db.execute(
                select(AgentExecution.agent_name, func.count())
                .where(AgentExecution.status == "failed")
                .group_by(AgentExecution.agent_name)
            ).all()
        }
        agent_performance = [
            AgentPerformanceItem(
                agent_name=str(name),
                executions_count=int(cnt),
                failed_count=failed_by_agent.get(str(name), 0),
                avg_seconds=round(float(avg_time or 0.0), 2),
            )
            for name, cnt, avg_time in agent_rows
        ]

        avg_exec_raw = db.execute(select(func.avg(AgentExecution.execution_time))).scalar_one()
        avg_execution_seconds = round(float(avg_exec_raw), 1) if avg_exec_raw is not None else None

        # Timeline aggregated cleanly in SQL using func.date(created_at)
        session_day_rows = db.execute(
            select(func.date(ResearchSession.created_at), func.count()).group_by(
                func.date(ResearchSession.created_at)
            )
        ).all()
        claim_day_rows = db.execute(
            select(func.date(VerifiedClaim.created_at), func.count())
            .where(VerifiedClaim.is_latest.is_(True))
            .group_by(func.date(VerifiedClaim.created_at))
        ).all()

        timeline_map: dict[str, dict[str, int]] = defaultdict(
            lambda: {"sessions": 0, "verified_claims": 0}
        )
        for day_val, cnt in session_day_rows:
            if day_val is not None:
                timeline_map[str(day_val)]["sessions"] = int(cnt)
        for day_val, cnt in claim_day_rows:
            if day_val is not None:
                timeline_map[str(day_val)]["verified_claims"] = int(cnt)

        activity_timeline = [
            ActivityPoint(
                day=day_key,
                sessions=vals["sessions"],
                verified_claims=vals["verified_claims"],
            )
            for day_key, vals in sorted(timeline_map.items())[-14:]
        ]

        return AnalyticsSummaryResponse(
            kpis=AnalyticsKpis(
                total_sessions=total_sessions,
                completed_sessions=completed_sessions,
                failed_sessions=failed_sessions,
                active_sessions=active_sessions,
                awaiting_approval_sessions=awaiting_approval,
                completion_rate=completion_rate,
                failure_rate=failure_rate,
                total_sources_collected=total_sources,
                average_sources_per_session=avg_sources,
                total_verified_claims=total_claims,
                average_verification_coverage=avg_coverage,
                average_execution_seconds=avg_execution_seconds,
            ),
            status_distribution=[
                StatusCountItem(status=st, count=cnt)
                for st, cnt in sorted(status_counts.items())
            ],
            verification_distribution=verification_distribution,
            credibility_breakdown=credibility_breakdown,
            agent_performance=agent_performance,
            activity_timeline=activity_timeline,
        )
