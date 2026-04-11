"""
LangGraph wiring.
Graph: screener → (analyst | reporter_empty) → news → probability → reporter
"""
from __future__ import annotations

from langgraph.graph import StateGraph, END

from src.state import AgentState
from src.nodes.screener import screener_node
from src.nodes.analyst import analyst_node
from src.nodes.news import news_node
from src.nodes.probability import probability_node
from src.nodes.reporter import reporter_node


def _route_after_screener(state: AgentState) -> str:
    """Route to analyst if stocks were found, otherwise jump straight to reporter."""
    if state.get("shortlisted"):
        return "analyst"
    return "reporter"


def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("screener", screener_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("news", news_node)
    graph.add_node("probability", probability_node)
    graph.add_node("reporter", reporter_node)

    graph.set_entry_point("screener")

    graph.add_conditional_edges(
        "screener",
        _route_after_screener,
        {
            "analyst": "analyst",
            "reporter": "reporter",
        },
    )

    graph.add_edge("analyst", "news")
    graph.add_edge("news", "probability")
    graph.add_edge("probability", "reporter")
    graph.add_edge("reporter", END)

    return graph


# Compiled graph (reused across requests)
compiled_graph = build_graph().compile()
