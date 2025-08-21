from .state import ListingState

def run(state: ListingState) -> ListingState:
    # For now, just echo inputs into raw so the pipeline flows.
    txt = state.input.get("text") or ""
    url = state.input.get("url")
    state.raw.ocr_text = f"{txt} [url={url}]" if url else txt
    state.raw.meta = {"note": "ingestion stub"}
    return state