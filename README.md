# SkillSync AI - AI-Powered Job Market Intelligence

SkillSync AI collects real job postings from public APIs and career sites, streams events through Apache Kafka, normalizes data into a unified schema, stores it in PostgreSQL relational tables, extracts skill intelligence, and provides analytical insights into hiring demand.

---

## Architecture Overview

```
[Job Sources]
├── Greenhouse API  ──┐
├── Lever API       ──┼──► Kafka Producers ──► [Kafka Topic: jobs.raw]
└── Web Scraper(BS4) ─┘                               │
                                                      ▼
[Kafka Streaming Layer]                     Kafka Consumer / Ingestor
                                                      │
                                                      ▼
[PostgreSQL Relational Layer]                load_jobs_to_postgres.py
├── companies                                         │
├── jobs ◄────────────────────────────────────────────┘
├── skills ◄─── extract_seed_skills.py
└── job_skills (junction) ──→ query_analytics.py (Market Insights)
```

---

## Quick Setup

### 1. Python Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Infrastructure Setup (Docker Compose)

Launch Apache Kafka (KRaft mode) locally in one command:

```powershell
docker compose up -d kafka
```

*(Kafka will be available on `localhost:9092` with topic `jobs.raw` ready for streaming.)*

---

## Phase 1: Data Collection & Normalization

Company targets are configured in `config/companies.yaml`. Run:

```powershell
# 1. Collect from APIs and web scraping
python scripts/collect_greenhouse.py
python scripts/collect_lever.py
python scripts/collect_scraped.py

# 2. Normalize and deduplicate into JSONL
python scripts/normalize_jobs.py
```

Output:
- Raw payloads preserved in `data/raw/greenhouse/`, `data/raw/lever/`, `data/raw/scraped/`
- Clean deduplicated dataset in `data/normalized/jobs.jsonl`

---

## Phase 2: PostgreSQL Storage & Skill Analytics

Load the normalized dataset into PostgreSQL, extract tech skill entities, and run market analytics:

```powershell
# 1. Ingest jobs and companies into PostgreSQL
python scripts/load_jobs_to_postgres.py

# 2. Extract tech skills & populate job_skills junction table
python scripts/extract_seed_skills.py

# 3. Run analytical SQL queries
python scripts/query_analytics.py
```

### Database Schema

- **`companies`**: `company_id` (PK), `name` (Unique), `created_at`
- **`jobs`**: `job_id` (PK, deterministic SHA256), `company_id` (FK), `title`, `description`, `location`, `posted_at`, etc.
- **`skills`**: `skill_id` (PK), `name` (Unique), `normalized_name`, `category`
- **`job_skills`**: Composite PK `(job_id, skill_id)`, `confidence`

---

## Phase 3: Apache Kafka Event Streaming

Kafka provides a decoupled streaming backbone for incoming job events:

```powershell
# 1. Start the Kafka Raw Job Consumer (Terminal 1)
python scripts/run_kafka_consumer.py

# 2. Start the Kafka Job Producer (Terminal 2)
# Publishes from all sources, or select: --source greenhouse | lever | scraped
python scripts/run_kafka_producer.py --source all
```

Consumed streaming events are logged in real time and optionally persisted to `data/consumed/jobs_stream.jsonl`.

---

## Testing

Run the full automated test suite (collectors, scrapers, database, Kafka pipeline):

```powershell
pytest
```