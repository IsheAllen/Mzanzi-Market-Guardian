from .state import ListingState

def run(state: ListingState) -> ListingState:
    # Trivial scoring for now:
    src = (state.input.get("url") or "").lower()
    score = 10 if "example.com" in src else 55
    label = "Safe" if score < 30 else "Review" if score < 60 else "High-Risk"
    state.risk.score = score
    state.risk.label = label
    state.risk.rationale = ["stub:domain_heuristic"]
    return state