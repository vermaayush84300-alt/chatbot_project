# Dataset Documentation

## 1. External Research Dataset: Microsoft TaskBench
- **Source:** `microsoft/Taskbench` on Hugging Face (`https://huggingface.co/datasets/microsoft/Taskbench`)
- **Splits API:** `https://datasets-server.huggingface.co/splits?dataset=microsoft%2FTaskbench`
- **License:** `mit` (from Hugging Face dataset card metadata)
- **Language:** `en`
- **Inspected Configurations & Splits:**
  - `dailylifeapis` (`split="test"`): **4,318** raw rows
  - `huggingface` (`split="test"`): **7,458** raw rows
  - `multimedia` (`split="test"`): **5,555** raw rows
  - **Total raw records:** **17,331**
- **Inspected Columns:** `['id', 'seed', 'n_tools', 'type', 'sampled_nodes', 'sampled_links', 'instruction', 'tool_steps', 'tool_nodes', 'tool_links']`

### Processing Results (`scripts/download_dataset.py` + `DatasetService`)
- Raw subsets and metadata stored under `data/raw/taskbench/`
- Normalized dataset saved under `data/processed/taskbench_normalized.parquet`, `taskbench_sample.jsonl`, and `taskbench_summary.json`
- Cleaning & validation summary:
  - Total raw records: **17,331**
  - Dropped missing values: **0**
  - Dropped duplicates: **1**
  - Dropped invalid JSON / empty tool nodes: **3**
  - **Total valid normalized records:** **17,327** (`huggingface`: 7,455, `multimedia`: 5,554, `dailylifeapis`: 4,318)
  - Graph types: `chain`: 9,350, `single`: 6,357, `dag`: 1,620
  - DAG valid records: **17,304**
  - Graphs with parallel branches: **1,245**

> **Important Distinction:** TaskBench is an external tool-planning research benchmark. Downloading or normalizing TaskBench does **not** mean an LLM has been trained, and TaskBench tool names are not OpenCrewBot business agents.

---

## 2. OpenCrewBot-Specific Evaluation Dataset
- **Location:** `data/evaluation/opencrewbot_eval_dataset.json`
- **Source:** Manually authored business planning scenarios created specifically for OpenCrewBot 2.0 Module 1 (completely separate from TaskBench).
- **Current Size:** **25 curated scenarios** (`EVAL-01` through `EVAL-25`) covering:
  - Overseas education market research & MeetUniversity / Aspirations scenarios
  - Competitor analysis & benchmarking
  - Student recruitment & 30-day content calendar planning
  - Sales analysis & funnel bottlenecks
  - Financial projections & business feasibility
  - Startup research & marketing strategy
  - GitHub repository review
  - Parallel multi-agent workflows, missing-capability human intervention cases, deadlines, and constraint extraction.
- **Roadmap Target:** Expand the curated suite toward 100 task-planning examples, 20 agent-selection scenarios, 20 dependency scenarios, and 20 complex multi-agent requests. (Only the 25 currently verified scenarios are claimed as collected.)
