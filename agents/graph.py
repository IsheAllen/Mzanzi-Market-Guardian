from langgraph.graph import StateGraph, END
from .state import ListingState
from . import ingestion, arbiter, report

sg = StateGraph(ListingState)

sg.add_node("ingest", ingestion.run)
sg.add_node("arbiter", arbiter.run)
sg.add_node("report", report.run)

sg.set_entry_point("ingest")
sg.add_edge("ingest", "arbiter")
sg.add_edge("arbiter", "report")
sg.add_edge("report", END)

graph = sg.compile()