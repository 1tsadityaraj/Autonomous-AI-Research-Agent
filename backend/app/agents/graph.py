"""LangGraph StateGraph construction and compilation for autonomous research."""

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agents.checkpointing import AgentRuntimeContext
from app.agents.nodes import (
    build_analysis_node,
    build_planner_node,
    build_report_node,
    build_research_node,
    build_verification_node,
)
from app.agents.state import ResearchState
from app.agents.supervisor import build_supervisor_node, route_after_supervisor


def build_research_graph(
    ctx: AgentRuntimeContext,
    checkpointer: BaseCheckpointSaver,
) -> CompiledStateGraph:
    """Compile the multi-agent research workflow with checkpoint persistence."""
    graph = StateGraph(ResearchState)

    graph.add_node("planner", build_planner_node(ctx))
    graph.add_node("research", build_research_node(ctx))
    graph.add_node("analysis", build_analysis_node(ctx))
    graph.add_node("verification", build_verification_node(ctx))
    graph.add_node("supervisor", build_supervisor_node(ctx))
    graph.add_node("report", build_report_node(ctx))

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "research")
    graph.add_edge("research", "analysis")
    graph.add_edge("analysis", "verification")
    graph.add_edge("verification", "supervisor")

    graph.add_conditional_edges(
        "supervisor",
        route_after_supervisor,
        {
            "research": "research",
            "report": "report",
        },
    )
    graph.add_edge("report", END)

    return graph.compile(checkpointer=checkpointer)
