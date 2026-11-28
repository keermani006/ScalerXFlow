"""
app/graph/workflow.py — LangGraph compilation (preserved from Colab).
"""

import logging

from langgraph.graph import END, START, StateGraph

from app.graph.nodes import (
    clarification_node,
    generate_answer,
    out_of_scope_node,
    retrieve_evidence,
    search_government_sources,
    understand_query,
)
from app.graph.state import QueueMitraState

logger = logging.getLogger(__name__)


def route_after_understanding(state: QueueMitraState) -> str:
    """Conditional edge: understand → clarification | search | out_of_scope."""

    if not state.get("is_government_related", False):
        return "out_of_scope"

    if state.get("needs_clarification", False):
        return "clarification"

    return "search"


def build_graph() -> StateGraph:
    """
    Build and compile the QueueMitra LangGraph.

    Graph topology (verbatim from Colab):

        START
          └─► understand
                ├─► clarification ──► END
                ├─► search ──► retrieve ──► answer ──► END
                └─► out_of_scope ──► END
    """

    graph = StateGraph(QueueMitraState)

    graph.add_node("understand", understand_query)
    graph.add_node("ask_clarification", clarification_node)
    graph.add_node("search", search_government_sources)
    graph.add_node("retrieve", retrieve_evidence)
    graph.add_node("generate_answer", generate_answer)
    graph.add_node("out_of_scope", out_of_scope_node)

    graph.add_edge(START, "understand")

    graph.add_conditional_edges(
        "understand",
        route_after_understanding,
        {
            "clarification": "ask_clarification",
            "search": "search",
            "out_of_scope": "out_of_scope",
        },
    )

    graph.add_edge("ask_clarification", END)
    graph.add_edge("search", "retrieve")
    graph.add_edge("retrieve", "generate_answer")
    graph.add_edge("generate_answer", END)
    graph.add_edge("out_of_scope", END)

    compiled = graph.compile()

    logger.info("QueueMitra LangGraph compiled successfully.")

    return compiled


# Module-level compiled graph (singleton)
queuemitra_graph = build_graph()
