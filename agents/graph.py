# agents/graph.py
from __future__ import annotations
from langgraph.graph import StateGraph
from apps.api.models import ListingState
from . import ingestion, extraction, arbiter, narrative, report
from . import search  # <— NEW

graph_builder = StateGraph(state_schema=ListingState)
graph_builder.add_node("ingest", ingestion.run)
graph_builder.add_node("extract", extraction.run)
graph_builder.add_node("market",  search.run)     # <— NEW
graph_builder.add_node("arbiter", arbiter.run)
graph_builder.add_node("narrative", narrative.run)
graph_builder.add_node("report", report.run)

graph_builder.set_entry_point("ingest")
graph_builder.add_edge("ingest", "extract")
graph_builder.add_edge("extract", "market")       # <— NEW
graph_builder.add_edge("market", "arbiter")       # <— NEW
graph_builder.add_edge("arbiter", "narrative")
graph_builder.add_edge("narrative", "report")
graph_builder.add_edge("report", "__end__")

graph = graph_builder.compile()