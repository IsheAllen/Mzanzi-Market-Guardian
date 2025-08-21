from fastapi import APIRouter, Form
from pydantic import BaseModel
from agents.graph import graph
from agents.state import ListingState

router = APIRouter()

class VerifyResponse(BaseModel):
    risk: dict
    report: dict

@router.post("/verify", response_model=VerifyResponse)
async def verify(url: str | None = Form(None), text: str | None = Form(None)):
    # Always start with a typed state
    state_in = ListingState(input={"url": url, "text": text})

    # Run the graph; it may return a dict or a ListingState
    out = graph.invoke(state_in.model_dump())  # pass dict for consistency

    # Coerce output to a ListingState, then serialize nested models to dicts
    out_state = ListingState(**out) if isinstance(out, dict) else out

    return VerifyResponse(
        risk=out_state.risk.model_dump(),
        report=out_state.report.model_dump(),
    )