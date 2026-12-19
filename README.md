# OpenCrewBot 2.0 — Module 1: Intelligent Chief of Staff

A standalone, modular implementation of **Module 1: Intelligent Chief of Staff** for OpenCrewBot 2.0.

> **Scope:** Module 1 translates natural-language user instructions into structured, dependency-validated multi-agent execution plans and enforces human-in-the-loop approval. **It does not execute specialized agents' actual downstream work** (that belongs to later modules).

---

## Key Capabilities

- **Natural Language Understanding (`instruction_parser.py` & `goal_extractor.py`)**: Extracts main goal, domain, requirements, constraints, deliverables, competitor count, priority, deadline, and missing information using a configurable structured-JSON LLM provider with a clearly labelled deterministic fallback.
- **Task Decomposition (`task_decomposer.py`)**: Breaks simple and complex requests into actionable subtasks with objectives, required capabilities, inputs, expected outputs, validation criteria, and dependencies.
- **Dynamic Agent Registry & Selection (`registry.py` & `agent_selector.py`)**: 8 initial planning agent definitions (`chief_of_staff`, `market_researcher`, `competitor_analyst`, `financial_analyst`, `marketing_strategist`, `data_analyst`, `developer_agent`, `report_writer`). Checks capabilities, availability, and permissions; leaves unmatched tasks unassigned and flags human intervention.
- **DAG Dependency Management (`dependency_manager.py` & `plan_validator.py`)**: NetworkX-backed DAG validation with cycle detection, self-dependency detection, unknown/duplicate task ID detection, topological ordering, and parallel stage identification.
- **SQLite Persistence & Human Approval (`crud.py` & `approval_service.py`)**: Persists planning requests, execution plans, tasks, agents, dependencies, and approval audit records across restarts.
- **Dataset Pipeline (`scripts/download_dataset.py` & `dataset_service.py`)**: Inspects, downloads, validates, deduplicates, and normalizes `microsoft/Taskbench` (`17,331` raw -> `17,327` valid normalized records), kept strictly separate from the curated OpenCrewBot evaluation dataset (`data/evaluation/opencrewbot_eval_dataset.json`).
- **Enterprise Web Interface (`frontend/`)**: Next.js + React + TypeScript + Tailwind CSS + ReactFlow interactive workflow DAG graph.

---

## Project Structure

```text
OpenCrewBot-2.0/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/chief_of_staff.py
│   │   ├── core/
│   │   │   ├── instruction_parser.py
│   │   │   ├── goal_extractor.py
│   │   │   ├── task_decomposer.py
│   │   │   ├── agent_selector.py
│   │   │   ├── dependency_manager.py
│   │   │   ├── planning_engine.py
│   │   │   └── plan_validator.py
│   │   ├── agents/
│   │   │   ├── registry.py
│   │   │   └── configurations/*.json
│   │   ├── services/
│   │   │   ├── llm_service.py
│   │   │   ├── dataset_service.py
│   │   │   └── approval_service.py
│   │   ├── models/planning.py
│   │   ├── schemas/planning.py
│   │   └── database/{db.py, crud.py}
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/
│   ├── components/
│   ├── services/api.ts
│   ├── hooks/useChiefOfStaff.ts
│   ├── types/planning.ts
│   └── package.json
├── data/
│   ├── raw/taskbench/
│   ├── processed/
│   └── evaluation/opencrewbot_eval_dataset.json
├── docs/
├── scripts/download_dataset.py
├── LICENSE
└── README.md
```

---

## Quick Start (Windows PowerShell)

### 1. Create Python environment & install backend dependencies
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 2. Configure environment variables

For OpenRouter on Windows, create a key at [OpenRouter Keys](https://openrouter.ai/settings/keys), then run the following from the project root. The script prompts for the key and updates `backend/.env`.

```powershell
powershell -ExecutionPolicy Bypass -File .\configure_openrouter.ps1
```

Restart the backend after running the script. In AI intelligence, select OpenRouter and send a real test request. The free router has usage limits.

For manual configuration, from the `backend` directory

```powershell
Copy-Item .env.example .env
# Optional: set LLM_PROVIDER=openai and LLM_API_KEY=... inside backend\.env
# For OpenRouter, create a key at https://openrouter.ai/settings/keys and set
# LLM_PROVIDER=openrouter, LLM_MODEL=openrouter/free, OPENROUTER_API_KEY=<your-key>
# Restart the backend after editing .env. Open AI intelligence and send a real
# provider test request to confirm the connection. Free models have usage limits.
# Leaving LLM_PROVIDER=auto without an API key runs the deterministic fallback cleanly.
# To use Gemini platform ADC instead of a Gemini API key, set
# LLM_PROVIDER=gemini_enterprise, LLM_MODEL=gemini-4-hydrogen,
# GOOGLE_CLOUD_PROJECT=<your-project-id>, GOOGLE_CLOUD_LOCATION=global,
# then run: gcloud auth application-default login
```

### 3. Start FastAPI backend
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API docs: http://127.0.0.1:8000/docs

### 4. Install frontend dependencies & start Next.js (new terminal)
```powershell
cd frontend
npm install
npm run dev
```
Web app: http://localhost:3000

### 5. Download & process Microsoft TaskBench
```powershell
cd ..
.\backend\.venv\Scripts\python.exe scripts\download_dataset.py
```

### 6. Run automated tests
```powershell
# Backend tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend tests
cd ..\frontend
npm test
```

---

## Deploy frontend and backend on Vercel

Create two Vercel projects from this repository.

1. Set the backend project Root Directory to `backend` and select the FastAPI preset. Set `LLM_PROVIDER`, `LLM_MODEL`, and the matching provider key in its Vercel environment variables. For OpenRouter, use `openrouter`, `openrouter/free`, and `OPENROUTER_API_KEY`.
2. Deploy the backend and open `/api/chief-of-staff/health` on its deployment URL. The response should contain `status: "ok"`.
3. Create the frontend project with Root Directory `frontend` and the Next.js preset. Set `BACKEND_URL` to `https://chatbot-project1-tmrv.onrender.com` in the frontend project's environment variables. Deploy it. The frontend forwards `/api/*` requests to that address.
4. Open the frontend URL and check `/api/chief-of-staff/health` on the frontend domain. Redeploy the frontend after changing `BACKEND_URL`, since rewrites are generated during the build.

Vercel deployments default to the supplied backend URL when `BACKEND_URL` is unset. Local development defaults to `http://127.0.0.1:8000`.

For persistent conversations and plans, set `DATABASE_URL` on the backend to a managed PostgreSQL connection string. The default SQLite database on Vercel uses temporary storage and may be lost between function instances. Existing local SQLite data is not migrated automatically. File artifacts and backups also need durable storage for production use.

## Linux / macOS Commands
```bash
# Backend
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Frontend (new terminal)
cd frontend && npm install && npm run dev

# Dataset & Tests
python scripts/download_dataset.py
cd backend && pytest -v
```
