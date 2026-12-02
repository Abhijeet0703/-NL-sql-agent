# NL-SQL Agent

> **Outcome:** Given a natural language question about a database, return the correct answer along with the SQL query that produced it.

An AI agent that converts natural language questions into SQL, executes them against a SQLite database, and returns both the answer and the query. Built with Google Gemini and full observability logging for every run.

## Quick Start (3 commands)

```bash
pip install -r requirements.txt
python setup_db.py
python run.py "How many customers are there?"
```

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure API key:**
   ```bash
   cp .env.example .env
   # Edit .env and add your Gemini API key
   ```

3. **Create the sample database:**
   ```bash
   python setup_db.py
   ```

## Usage

### Single question
```bash
python run.py "What are the top 5 products by revenue?"
```

### Interactive mode
```bash
python run.py
# Prompts for a question
```

### Batch run (20+ inputs for Phase 2 analysis)
```bash
python batch_run.py              # all 24 questions
python batch_run.py --ids 1 5 12 # specific questions only
```

## Architecture

```
Question
   │
   ▼
┌─────────────────┐
│  1. get_schema   │  Retrieve table names, columns, types, sample rows
└────────┬────────┘
         ▼
┌─────────────────┐
│  2. generate_sql │  Gemini turns question + schema → SQL
└────────┬────────┘
         ▼
┌─────────────────┐
│  3. execute_query│  Run SQL against SQLite
│     (+ retry)    │  On error → fix_sql → retry (up to 3×)
└────────┬────────┘
         ▼
┌──────────────────┐
│ 4. generate_answer│  Gemini turns results → natural language
└────────┬─────────┘
         ▼
      Answer + SQL + Log
```

## Logging

Every run writes a structured JSON log to `logs/`:

- `logs/<date>_<run_id>.json` – individual run log
- `logs/<date>_combined.jsonl` – all runs in one file (for batch analysis)

Each log captures: input, every tool call with inputs/outputs/timing, token usage, final output, and total cost.

## Project Structure

```
├── agent.py        # Core agent orchestrator
├── tools.py        # DB tools: schema retrieval + query execution
├── llm.py          # Gemini API wrapper with token tracking
├── logger.py       # Structured JSON logging
├── config.py       # Centralized configuration
├── run.py          # CLI: single question
├── batch_run.py    # CLI: batch run 24 test inputs
├── setup_db.py     # Creates sample e-commerce database
├── inputs.json     # 24 test questions (easy → hard)
├── data/           # SQLite database (created by setup_db.py)
└── logs/           # Run logs (created automatically)
```

## Sample Database

An e-commerce dataset with:
- **100 customers** (10 with zero orders)
- **37 products** across 5 categories (2 out-of-stock)
- **500 orders** with statuses: delivered, shipped, pending, cancelled, returned
- **~1300 order items**

## Configuration

Set these in `.env` or as environment variables:

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | *(required)* | Your Google Gemini API key |
| `MODEL_NAME` | `gemini-3.5-flash-lite` | Gemini model to use |
| `DB_PATH` | `data/store.db` | Path to SQLite database |
| `MAX_RETRIES` | `3` | Max SQL execution retries |
| `LOG_DIR` | `logs` | Directory for log files |
