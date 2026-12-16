# OpenCrewBot 2.0 — Module 3 Architecture

```text
Module 2 Completed Execution (Tasks, Artifacts, Evidence, Reports)
       │
       ▼
MemoryIngestionEngine (idempotent, secret-redacting, duplicate & conflict detection)
       │
       ├──► Working / Episodic / Semantic / Procedural / Agent / Organizational Memory
       ├──► Local Vector Store Adapter (TF-IDF / Cosine + optional external provider)
       └──► Knowledge Graph Engine (Entities + Typed Relationships + Evidence)
       │
       ▼
HybridRetrievalEngine (Access Control -> Keyword + Semantic -> Ranking -> Prompt-Injection Guard)
       │
       ├──► Module 1 Planning (reusable background & procedures)
       └──► Module 2 Execution (task-scoped authorized memory context)
```
