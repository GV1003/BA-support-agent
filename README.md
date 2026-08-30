# BA Support System v2

A local-first AI support system with:

- Streamlit frontend
- FastAPI backend
- Grok LLM for final natural-language synthesis
- SQLite as the complete local persistence layer
- L1 semantic RAG for PDF knowledge
- L2 **semantic AI orchestrator** — NOT keyword/rule routing and NOT LLM routing
- DB, Log, Application, API, and Infrastructure agents
- L2 semantic memory: previous questions, selected agents, findings, answers, and embeddings are stored in SQLite
- L3 human escalation queue

## What makes L2 different?

L2 does not contain a table such as:

```text
"database" -> DB agent
"log"      -> Log agent
```

It also does not ask Grok which agent to select.

Instead, every agent has a semantic capability profile. The user's query is embedded with a Sentence Transformer. The orchestrator compares the query vector with:

1. Agent capability vectors.
2. Previously solved support-case vectors.
3. The current L1 retrieval state.

It scores candidate agents semantically and selects the best agents. If the selected agents produce insufficient evidence, the orchestrator performs another planning cycle and can select additional agents. The final Grok call only converts structured evidence into a human-readable diagnosis; Grok is not the router.

This is an embedding-based AI router/orchestrator. It is deterministic at inference time for the same stored state, but the routing decision is based on semantic vector representations rather than manually written keyword rules.

## Local SQLite database

Everything is stored in:

```text
backend/data/ba_support.db
```

It contains:

- `documents` — indexed PDFs
- `chunks` — PDF chunks and embeddings
- `agent_profiles` — agent descriptions and capability embeddings
- `support_cases` — historical questions, selected agents, findings, answers, and query embeddings
- `incidents` — L3 tickets
- `conversations` — chat audit/history

If the database is empty:

- L1 has no PDF knowledge, so it cannot answer from documents.
- L2 still works because agent profiles are initialized automatically.
- L2 can run live diagnostic agents.
- Historical semantic memory starts empty and becomes useful after solved cases are stored.

## Setup

Python 3.10+ recommended.

```bash
cd BA_Support_System_v2
python -m venv .venv

# Linux/macOS
source .venv/bin/activate

# Windows:
# .venv\Scripts\activate

pip install -r backend/requirements.txt
```

Create `.env`:

```env
XAI_API_KEY=your_xai_api_key
GROK_MODEL=grok-4.6

DATABASE_PATH=backend/data/ba_support.db
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

RAG_TOP_K=5
RAG_MIN_SCORE=0.62

L2_AGENT_MIN_SCORE=0.34
L2_MAX_AGENTS_PER_CYCLE=3
L2_MAX_CYCLES=2
L2_MEMORY_MIN_SCORE=0.70
L2_MIN_EVIDENCE=1

BA_APP_HEALTH_URL=http://localhost:8000/health
BA_API_HEALTH_URL=http://localhost:8000/health
BA_LOG_PATH=backend/data/sample_app.log
```

## Run backend

```bash
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs:

```text
http://localhost:8000/docs
```

## Run frontend

In another terminal:

```bash
source .venv/bin/activate
streamlit run frontend/app.py
```

## Use the system

### 1. Add PDFs

Open **Knowledge Base** and upload support manuals/SOPs.

The pipeline is:

```text
PDF
 -> text extraction
 -> chunking
 -> Sentence Transformer embedding
 -> SQLite
```

### 2. Ask a question

```text
How do I fix the BA application database timeout?
```

L1 first searches the PDF knowledge base.

If L1 has insufficient confidence:

```text
L2
 -> semantic agent scoring
 -> select agents
 -> execute agents
 -> inspect evidence
 -> optionally select more agents
 -> retrieve similar historical cases
 -> Grok synthesizes diagnosis
```

If evidence remains insufficient:

```text
L3
 -> incident saved to SQLite
 -> human queue in Streamlit
```

### 3. Historical memory

Every L2 case is stored.

A future semantically similar question can retrieve the previous case even if the wording is different.

Example:

First question:

```text
BA service cannot connect to the database
```

Later:

```text
The application is unable to establish DB connectivity
```

The words are different, but the embedding vectors can still be close.

The previous case becomes context for the new orchestration cycle.

## Important safety boundary

Agents in this project are read-only diagnostic tools. Do not give an LLM unrestricted shell, SQL, restart, delete, or modification access.

For production, add:

- authentication/RBAC
- audit logging
- tool allowlists
- approval workflow for mutations
- secret management
- rate limiting
- encryption
- monitoring
- evaluation dataset
