from .state import ListingState

def run(state: ListingState) -> ListingState:
    state.report.url = "/r/stub"
    state.report.pdf_url = None
    return state