# Mzanzi Market

A multi-agent AI system for real-time product verification, risk scoring, and market analysis.

---

## 🚦 Multi-agent orchestration with LangGraph

- **Ingestion Agent**: Runs OCR + text parsing.
- **Arbiter Agent**: Normalizes structured data per category (car, phone, laptop, appliance).
- **Market Agent**: Queries Google Custom Search API for real-time market averages.
- **Risk Agent**: Assigns fraud likelihood score based on heuristics and product type.
- **Report Agent**: Generates structured AI report (Summary → Detailed Analysis → Conclusion).
- Supports **cars, phones, laptops, appliances** (extensible).
- Professional **web UI** (`static/index.html`) with PDF download of reports.
- Smart **risk scoring logic** varies by category (cars vs. phones vs. appliances).
- Anti-scam quick tips embedded in UI.

---

## 📂 Project Structure

```
agents/
│   ├── arbiter.py     # Category & field normalization
│   ├── search.py      # Google CSE integration (market averages)
│   ├── risk.py        # Risk scoring logic
│   └── graph.py       # LangGraph orchestration of agents
├── apps/
│   └── api/
│       ├── main.py    # FastAPI app entrypoint
│       └── routes/
│           └── verify.py  # /verify endpoint
├── static/
│   └── index.html     # Frontend UI
├── .env               # API keys (Google CSE, etc.)
├── requirements.txt   # Python dependencies
└── README.md          # This file
```

---

## ⚙️ Setup

1. **Clone & enter project**
   ```bash
   git clone <your_repo_url> mzanzi_market
   cd mzanzi_market
   ```

2. **Create virtual environment**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set environment variables**

   Add your API keys in `.env`:
   ```
   GOOGLE_API_KEY=your_google_api_key
   GOOGLE_CSE_ID=your_custom_search_engine_id
   TESSERACT_CMD=/opt/homebrew/bin/tesseract
   ```

   Load them into your shell:
   ```bash
   export $(grep -v '^#' .env | xargs)
   ```

5. **Start FastAPI with uvicorn**
   ```bash
   uvicorn apps.api.main:app --reload --host 0.0.0.0 --port 8000
   ```
   - UI: http://127.0.0.1:8000
   - API docs: http://127.0.0.1:8000/docs

---

## 🧪 Testing

- **Text listing:**
  ```bash
  curl -s -X POST -F "text=R 469 000 | 2020 BMW X1 sDrive18i xLine | 46 000 km | Automatic | Craigavon, Sandton" \
    "http://127.0.0.1:8000/verify?debug=true" | jq .
  ```

- **Image listing:**
  ```bash
  curl -s -X POST --form "image=@/path/to/listing.png" \
    "http://127.0.0.1:8000/verify?debug=true" | jq .
  ```

---

## 🛠 Dependencies

- FastAPI (backend framework)
- Uvicorn (ASGI server)
- LangGraph (multi-agent orchestration)
- Pydantic (data models)
- Pillow (image preprocessing for OCR)
- pytesseract (OCR engine wrapper)
- Requests (Google CSE API calls)
- python-dotenv (environment variable loader)

Install core dependencies:
```bash
pip install fastapi uvicorn langgraph pydantic pillow pytesseract requests python-dotenv
```

---

## 💡 Demo Ideas

- Upload a BMW listing screenshot.
- Upload an iPhone listing screenshot.
- Upload a Smeg toaster screenshot.
- Show AI report, market averages, and PDF export.

---
