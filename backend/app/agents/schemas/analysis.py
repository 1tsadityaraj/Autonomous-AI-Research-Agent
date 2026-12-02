"""Structured Pydantic output schemas for the Analysis Agent."""

from pydantic import BaseModel, Field


class AnalyzedFindingItem(BaseModel):
    """Single synthesized finding grounded in specific collected source IDs."""

    topic: str = Field(..., min_length=2, max_length=200)
    finding_text: str = Field(..., min_length=15)
    supporting_source_ids: list[str] = Field(..., min_length=1)
    relevance_score: float = Field(..., ge=0.0, le=1.0)
    confidence_score: float = Field(..., ge=0.0, le=1.0)


class TopicAnalysisGroup(BaseModel):
    """Subtopic synthesis grouping patterns and trends."""

    topic: str
    synthesis: str
    trends_and_patterns: list[str] = Field(default_factory=list)
    supporting_source_ids: list[str] = Field(default_factory=list)


class SourceComparisonItem(BaseModel):
    """Cross-source comparison or detected contradiction."""

    dimension: str
    comparison_notes: str
    is_contradiction: bool = False
    source_ids: list[str] = Field(default_factory=list)


class AnalysisAgentOutput(BaseModel):
    """Structured analysis batch output produced by the Analysis Agent."""

    batch_summary: str = Field(..., min_length=20)
    findings: list[AnalyzedFindingItem] = Field(default_factory=list)
    topic_groups: list[TopicAnalysisGroup] = Field(default_factory=list)
    comparisons_and_contradictions: list[SourceComparisonItem] = Field(default_factory=list)
    knowledge_gaps: list[str] = Field(default_factory=list)
