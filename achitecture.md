# Mzansi Market Guardian — System Architecture

**Version:** 1.0  
**Author:** Ishe Allen  
**Stack:** FastAPI • LangGraph • OCR (Tesseract) • Google Custom Search API • Vanilla JS UI

---

## 1) High-Level Overview

Mzansi Market Guardian is a multi‑agent system that ingests marketplace listings (text and/or screenshots), extracts structured facts (make/model/year/price/etc.), estimates market value via live web search, computes a category‑aware risk score, and generates a concise AI report. It exposes a `/verify` API (FastAPI) and a minimal SPA web UI (`static/index.html`) that shows results and exports a PDF.

---

## 2) Visual System Flow (Agent Orchestration)

```mermaid
flowchart LR
    subgraph Client[Web UI (index.html)]
      A1[Paste Text]:::ui -->|FormData| S[/POST /verify?debug=true/]
      A2[Upload Image]:::ui -->|FormData| S
    end

    subgraph API[FastAPI App (apps/api)]
      S -->|build ListingState| G[LangGraph]
    end

    subgraph Agents[LangGraph Agents (agents/*)]
      G --> I[Ingestion Agent\n(ingestion.py)]
      I --> E[Extraction Agent\n(extraction.py)]
      E --> ARB[Arbiter Agent\n(arbiter.py)]
      ARB --> M[Market Agent\n(search.py)]
      M --> R[Risk Agent\n(risk.py)]
      R --> N[Narrative/Report Agent\n(narrative.py + report.py)]
    end

    N --> SOUT[Structured Output]
    SOUT -->|JSON payload| Client

    classDef ui fill:#0b3a63,stroke:#0a2d4c,color:#fff;
```

**Execution path:**  
UI → /verify → LangGraph pipeline: Ingestion → Extraction → Arbiter → Market → Risk → Narrative/Report → JSON → UI render + PDF export.

---

## 3) Agent Responsibility Matrix

| Agent            | File(s)                                   | Purpose                                                        | Inputs                    | Outputs                                 | Notes                                                                                  |
|------------------|-------------------------------------------|----------------------------------------------------------------|---------------------------|-----------------------------------------|----------------------------------------------------------------------------------------|
| **Ingestion**    | `agents/ingestion.py`                     | Merge raw text and OCR from images                             | `text`, `image_bytes`, `debug` | `combined_text`, `raw_excerpt`, `__debug_ingestion__` | Tesseract OCR (dual PSM passes), image preprocessing (Pillow)                          |
| **Extraction**   | `agents/extraction.py`                    | Regex/heuristics to extract price, year, km, etc.              | `combined_text`            | `struct` (pydantic `ExtractedStruct`)   | Handles cars/phones/laptops/appliances keywords                                        |
| **Arbiter**      | `agents/arbiter.py`                       | Normalizes fields per category, merges user text & OCR         | `struct`, raw clues        | Updated `struct`                        | Ensures category-aware field presence; respects user text overrides                    |
| **Market**       | `agents/search.py`                        | Google CSE API, parse prices, compute avg/min/max              | `struct` (make/model/year) | `meta.market`, `meta.price_checks`      | ZA bias, outlier trimming, ZAR normalization                                           |
| **Risk**         | `agents/risk.py`                          | Category-aware risk scoring                                    | `struct`, `meta.market`    | `risk.score`, `label`, `rationale`      | Different weights for cars vs phones/laptops/appliances                                 |
| **Narrative/Report** | `agents/narrative.py`, `agents/report.py` | 3‑paragraph AI report (+ summary & conclusion) and report link | `struct`, `risk`, `meta`   | `report.url`, HTML for PDF              | Uses same market data + risk rationale for consistency                                 |
| **Orchestration**| `agents/graph.py`                         | Compiles the agent graph                                       | —                         | `graph`                                 | Entry → edges → end                                                                    |

---

## 4) Communication Protocols (State & Contracts)

### 4.1 Core State Shape (`apps/api/models/types.py`)
```python
class ListingState(BaseModel):
    text: Optional[str] = None
    image_bytes: Optional[bytes] = None
    debug: bool = False

    combined_text: str = ""
    raw_excerpt: Optional[str] = None

    struct: ExtractedStruct = Field(default_factory=ExtractedStruct)
    risk: Risk = Field(default_factory=Risk)
    report: Report = Field(default_factory=Report)

    __debug_ingestion__: Optional[Dict[str, Any]] = None
    # meta: added dynamically (e.g., market outputs)
```
**Contract:** Each agent returns a dict delta `{...}` that merges into the ListingState. Agents must not drop unknown keys; they should only update what they own.

### 4.2 Agent I/O Contracts

- Ingestion → Extraction: Provides `combined_text` (merged text/OCR).
- Extraction → Arbiter: Provides `struct` with raw fields.
- Arbiter → Market: Provides normalized `struct` (category + fields).
- Market → Risk: Provides `meta.market` + `meta.price_checks`.
- Risk → Narrative/Report: Provides `risk` + `struct` + `meta` for report paragraphs.
- Narrative/Report → API: Provides `report.url` (and HTML for PDF if implemented).

---

## 5) Tool Integration Map

```mermaid
graph LR
    UI[Web UI<br/>static/index.html] -->|FormData| API[/FastAPI /verify/]
    API -->|ListingState| LangGraph[LangGraph Graph]

    subgraph Tools
      T1[Pillow]:::tool --> T2[Tesseract (pytesseract)]:::tool
      T3[Google Custom Search API<br/>(requests)]:::tool
    end

    LangGraph -->|image preproc| T1
    LangGraph -->|OCR| T2
    LangGraph -->|market query| T3

    classDef tool fill:#1e2a35,stroke:#203040,color:#cfe7ff;
```

- **OCR:** Pillow (grayscale/contrast/resize) → pytesseract (PSM 6 + 11 passes) → extracted text.
- **Market:** Google CSE (search.py) → parse Rand prices → outlier‑trim → average.

---

## 6) Data Flow Architecture

```mermaid
sequenceDiagram
  participant UI as Web UI
  participant API as FastAPI /verify
  participant GR as LangGraph
  participant ING as Ingestion
  participant EXT as Extraction
  participant ARB as Arbiter
  participant MRK as Market (CSE)
  participant RSK as Risk
  participant REP as Narrative/Report

  UI->>API: POST /verify (text?, image?)
  API->>GR: ListingState(text, image_bytes, debug)
  GR->>ING: run()
  ING-->>GR: combined_text, raw_excerpt, __debug_ingestion__
  GR->>EXT: run()
  EXT-->>GR: struct (raw fields)
  GR->>ARB: run()
  ARB-->>GR: struct (normalized)
  GR->>MRK: run()
  MRK-->>GR: meta.market, meta.price_checks
  GR->>RSK: run()
  RSK-->>GR: risk(score, label, rationale)
  GR->>REP: run()
  REP-->>GR: report.url (+ HTML)
  GR-->>API: merged state
  API-->>UI: JSON payload (struct, risk, meta, report)
```

---

## 7) Error Handling & Recovery

- **OCR not installed:** `ingestion.py` gracefully disables OCR and returns empty OCR text; UI shows “Please upload image or paste text.”
- **CSE errors (403/429/5xx):** `search.py` returns `ok:false` with reason, no crash; risk logic tolerates missing market.
- **Agent failures:** LangGraph edges are simple; any thrown error is logged and returned as a 500 with context.
- **Partial submissions (only text or only image):** Supported; Arbiter merges user‑provided text fields (if present) to override weaker OCR.

---

## 8) Performance & Optimization

- OCR preproc reduces noise and improves accuracy; dual-pass PSM can lift recall.
- Quantile trimming (q10–q90) eliminates extreme market outliers before averaging.
- Minimal payload: API prunes bytes; `verify.py` uses a `_clean_for_json` to ensure safe JSON.
- Caching (future): can memoize CSE results per (make, model, year) for N minutes.

---

## 9) Security & Privacy

- No raw images or PII are persisted by default.
- API keys loaded from `.env`, not embedded in client.
- The UI never receives any secrets.

---

## 10) How to Save & Share

- **Primary:** Save this file as `docs/architecture.md` (Markdown renders beautifully on GitHub).
- **Optional PDF for interviews:**
  ```bash
  # Install once
  brew install pandoc
  # Export
  pandoc docs/architecture.md -o docs/architecture.pdf
  ```