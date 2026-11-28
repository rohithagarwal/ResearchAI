# ResearchAI – Autonomous Multi-Stage Research Agent

ResearchAI is an autonomous deep research platform combining a LangGraph-orchestrated multi-model agentic backend with an interactive React/Tailwind frontend. It plans multi-angle investigations, searches the live web, extracts full-text page content, fact-checks key assertions, maintains cross-session SQLite research memory, and synthesizes structured analytical reports.

---

## Architecture Overview

```
                      ┌────────────────────────────────────┐
                      │          React + Vite UI           │
                      │   (Interactive Research Dashboard) │
                      └─────────────────┬──────────────────┘
                                        │ HTTP REST (JSON)
                                        ▼
                      ┌────────────────────────────────────┐
                      │          FastAPI Backend           │
                      │        (LangGraph Workflow)        │
                      └────┬────────────┬─────────────┬────┘
                           │            │             │
                           ▼            ▼             ▼
                     ┌──────────┐ ┌───────────┐ ┌──────────┐
                     │  Sarvam  │ │  Tavily & │ │OpenRouter│
                     │   105B   │ │Page Reader│ │ Nemotron │
                     │ Planner/ │ │ToolExecutr│ │ReportGen │
                     │Evaluator │ └─────┬─────┘ └──────────┘
                     └──────────┘       │
                                        ▼
                             ┌─────────────────────┐
                             │   Research Memory   │
                             │  (SQLite Database)  │
                             └─────────────────────┘
```

---

## Project Structure

```
ResearchAI/
├── backend/                  # FastAPI & LangGraph agent engine
│   ├── app/                  # Agent core modules
│   │   ├── fact_checker.py   # Claim extraction & verification
│   │   ├── llm_config.py     # Sarvam AI model configuration
│   │   ├── memory_tool.py    # SQLite research memory & retrieval
│   │   ├── page_reader.py    # BeautifulSoup & PDF document parser
│   │   ├── report_generator.py # OpenRouter synthesis engine
│   │   ├── research_graph.py # LangGraph StateGraph workflow
│   │   ├── search_tool.py    # Tavily live web search tool
│   │   └── tool_selector.py  # Dynamic tool selection logic
│   ├── backend/
│   │   └── main.py           # FastAPI entry point & REST endpoints
│   ├── tests/                # Automated pytest test suite (11 tests)
│   ├── requirements.txt      # Python dependencies
│   ├── .env.example          # Backend environment template
│   └── .gitignore
├── frontend/                 # React 18 + Vite + Tailwind CSS SPA
│   ├── src/
│   │   ├── components/       # UI shells, cards, metrics, timelines
│   │   ├── pages/            # Home, Workspace, Findings, Reports
│   │   ├── services/         # API service layer (researchService.js)
│   │   ├── App.jsx           # Routing & layout
│   │   └── main.jsx          # Entry mount
│   ├── package.json          # Node dependencies
│   ├── vite.config.js        # Vite configuration
│   ├── .env.example          # Frontend environment template
│   └── .gitignore
├── .gitignore
└── README.md
```

---

## Backend Setup & Local Run

1. **Navigate to the backend folder**:
   ```bash
   cd backend
   ```

2. **Create and activate a virtual environment**:
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env with your SARVAM_API_KEY, OPENROUTER_API_KEY, and TAVILY_API_KEY
   ```

5. **Run the test suite**:
   ```bash
   pytest tests/test_fact_checker.py tests/test_fact_checker_executor.py tests/test_phase9.py -v
   ```

6. **Start the FastAPI server**:
   ```bash
   uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
   ```
   API Docs available at: `http://localhost:8000/docs`

---

## Frontend Setup & Local Run

1. **Navigate to the frontend folder**:
   ```bash
   cd frontend
   ```

2. **Install dependencies**:
   ```bash
   npm install
   ```

3. **Start the development server**:
   ```bash
   npm run dev
   ```
   Access the UI at: `http://localhost:5174`

---

## Deployment Configuration

- **Frontend**: Deploy `frontend` directory to [Vercel](https://vercel.com) (Framework: Vite). Set `VITE_API_BASE_URL` to your live backend URL.
- **Backend**: Deploy `backend` directory to [Render](https://render.com) (Web Service). Start command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`.
- **Database**: Cloud SQLite via [Turso](https://turso.tech) for persistent multi-session research memory.
