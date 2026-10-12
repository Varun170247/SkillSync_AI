# SkillSync AI - AI-Powered Job Market Intelligence

SkillSync AI collects real job postings from public APIs and career sites, streams events through Apache Kafka, normalizes data into a unified schema, stores it in PostgreSQL relational tables, extracts skill intelligence via NLP taxonomy mapping, and provides analytical insights into hiring demand at scale.

---

## Architecture Overview

```text
[Job Sources]
├── Greenhouse API  ──┐
├── Lever API       ──┼──► Kafka Producers ──► [Kafka Topic: jobs.raw]
├── The Muse API    ──┤                               │
└── Web Scraper(BS4) ─┘                               ▼
                                            Kafka Consumer / Ingestor
                                                      │
                                                      ▼
[Storage & Normalization Layer]               normalize_jobs.py
├── Compressed Raw (.json.gz)                         │
└── Normalized JSONL (jobs.jsonl) ────────────────────┤ (91,024 Unique Jobs)
                                                      │
                                                      ▼
[PostgreSQL Relational Layer]                load_jobs_to_postgres.py
├── companies (583 registered)                        │
├── jobs (91,024 unique PKs) ◄────────────────────────┘
├── job_snapshots (91,024 SCD rows)
├── skills (45 catalog skills) ◄─── extract_seed_skills.py (NLP Extraction)
└── job_skills (34,789 links) ───► query_analytics.py (Market Insights)
```

---

## Live System Metrics (Verified on Neon Cloud PostgreSQL)

| Metric | Measured Value | Constraint / Target | Status |
| :--- | :--- | :--- | :--- |
| **Total Unique Jobs (`jobs`)** | **91,024** | $\ge 90,000$ | **Surpassed** |
| **Distinct `job_id` Primary Keys** | **91,024** | $91,024$ | **0 Gaps** |
| **Duplicate `job_id` Count** | **0** | $0$ | **Clean** |
| **Companies Registered** | **583** | Market Diversity | **Verified** |
| **Historical Snapshots (`job_snapshots`)** | **91,024** | $1 : 1$ Initial SCD | **Verified** |
| **Total Job-Skill Links (`job_skills`)** | **34,789** | Multi-label NLP | **Verified** |
| **Local Data Directory Size** | **695.32 MB** | $< 1\text{ GB}$ Hard Cap | **Pass (30% buffer)** |
| **PostgreSQL Schema Usage** | **246 MB** | $< 500\text{ MB}$ Neon Free Tier | **Pass (51% buffer)** |
| **Automated Test Suite** | **29 passed** | 100% Pass Rate | **Verified** |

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

## Pipeline Execution by Phase

### Phase 1: Multi-Source Data Collection & Normalization

Company targets and board tokens are configured in `config/companies.yaml`.

```powershell
# 1. Collect from APIs and web scraping
python scripts/collect_greenhouse.py
python scripts/collect_lever.py
python scripts/collect_scraped.py

# 2. Normalize and deduplicate into JSONL
python scripts/normalize_jobs.py
```

- Raw payloads preserved in `data/raw/{source}/`
- Clean deduplicated dataset output to `data/normalized/jobs.jsonl`

---

### Phase 2: PostgreSQL Relational Storage & Initial Analytics

Load baseline datasets into PostgreSQL, extract entities, and run initial queries:

```powershell
# 1. Ingest jobs and companies into PostgreSQL
python scripts/load_jobs_to_postgres.py

# 2. Extract tech skills & populate job_skills junction table
python scripts/extract_seed_skills.py

# 3. Run analytical SQL queries
python scripts/query_analytics.py
```

#### Database Schema
- **`companies`**: `company_id` (PK), `name` (Unique), `created_at`
- **`jobs`**: `job_id` (PK, deterministic SHA-256), `company_id` (FK), `title`, `description` (capped to 1,200 chars for quota safety), `location`, `posted_at`, etc.
- **`job_snapshots`**: `snapshot_id` (PK), `job_id` (FK), `title`, `location`, `description_hash`, `status`, `change_type`, `valid_from` (SCD tracking)
- **`skills`**: `skill_id` (PK), `name` (Unique), `normalized_name`, `category`
- **`job_skills`**: Composite PK `(job_id, skill_id)`, `confidence`
- **`pipeline_runs`**: `run_id` (PK), `stage`, `records_fetched`, `records_inserted`, `status`, `duration_seconds`

---

### Phase 3: Apache Kafka Event Streaming

Kafka provides a decoupled streaming backbone for incoming job events:

```powershell
# 1. Start the Kafka Raw Job Consumer (Terminal 1)
python scripts/run_kafka_consumer.py

# 2. Start the Kafka Job Producer (Terminal 2)
# Publishes from all sources, or select: --source greenhouse | lever | scraped | muse
python scripts/run_kafka_producer.py --source all
```

---

### Phase 4: Scalable Job Collection & Cloud Database Ingestion (90,000+ Jobs)

Phase 4 scales the data pipeline toward 100,000 real job postings while maintaining storage quotas:

```powershell
# 1. High-throughput segmented collection across categories, states, and sorting orders
python scripts/bulk_collect_muse.py --workers 16
python scripts/collect_final_states.py
python scripts/collect_descending_muse.py

# 2. Parallel in-memory normalization & deduplication
python scripts/normalize_jobs.py

# 3. Batched multi-row upsert into Neon PostgreSQL (1,200 rows/batch)
python scripts/load_jobs_to_postgres.py
```

#### Key Engineering Features
- **The Muse API Limit Handling**: Bypasses the `page < 100` restriction by querying multi-dimensional segments (categories, seniority levels, 24 US states, and `descending=true`), unlocking >150,000 unique jobs.
- **Transparent Gzip Compression**: Raw responses are stored and streamed as `.json.gz` via `storage/json_storage.py`, reducing disk usage by 90% and staying well under the 1 GB ceiling (**695 MB** total).
- **Quota-Safe Cloud Ingestion**: Descriptions in PostgreSQL are capped at 1,200 characters while preserving full data locally, keeping the Neon schema size at **246 MB** (well under the 500 MB free tier limit).
- **High Throughput**: Multi-row batch upserts achieve **>350 jobs/sec** with zero failed records.

---

### Phase 5: High-Speed NLP Skill Extraction & Market Analytics

Extract structured skills across 91,024 job postings and query the analytics model:

```powershell
# 1. Run NLP skill extraction with keyword pre-filtering (>925 jobs/sec)
python scripts/extract_seed_skills.py

# 2. Execute Phase 5 analytical market queries
python scripts/query_analytics.py

# 3. Run full database & storage audit
python scripts/audit_database.py
```

#### Analytical Insights from 91,024 Postings

##### Top In-Demand Skills
1. **Machine Learning** — 4,034 postings (4.4%)
2. **Python** — 3,097 postings (3.4%)
3. **AWS** — 2,372 postings (2.6%)
4. **SQL** — 2,063 postings (2.3%)
5. **LLM** — 1,762 postings (1.9%)
6. **Azure** — 1,676 postings (1.8%)
7. **GCP** — 1,675 postings (1.8%)
8. **Kubernetes** — 1,372 postings (1.5%)
9. **Java** — 1,335 postings (1.5%)
10. **Databricks** — 1,154 postings (1.3%)

##### Top Skill Co-Occurrences
1. **AWS + GCP** — 1,570 jobs
2. **AWS + Azure** — 1,532 jobs
3. **Azure + GCP** — 1,394 jobs
4. **Python + Machine Learning** — 1,186 jobs
5. **Python + AWS** — 1,077 jobs
6. **Python + SQL** — 1,039 jobs

##### Workplace Distribution
- **On-site / Hybrid**: 86,650 jobs (95.2%)
- **Remote**: 4,314 jobs (4.7%)
- **Unspecified**: 60 jobs (0.1%)

---

## Testing

Run the complete 29-test automated test suite:

```powershell
pytest
```

```text
tests\test_collectors.py ...                                             [ 10%]
tests\test_database.py ..                                                [ 17%]
tests\test_kafka_pipeline.py ....                                        [ 31%]
tests\test_normalizer.py ..                                              [ 37%]
tests\test_phase4.py .....                                               [ 55%]
tests\test_phase5.py ......                                              [ 75%]
tests\test_scraper.py ...                                                [ 86%]
tests\test_skill_extraction.py ...                                       [ 96%]
tests\test_storage.py .                                                  [100%]

============================= 29 passed in 2.58s ==============================
```