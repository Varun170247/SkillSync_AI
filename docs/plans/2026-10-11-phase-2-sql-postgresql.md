# Phase 2: SQL + PostgreSQL Implementation Plan

**Goal:** Implement the relational data storage layer with PostgreSQL, ingest normalized job postings from Phase 1, extract initial tech skills into relational entities, and execute analytical SQL queries to answer market demand questions.

**Architecture:**
- PostgreSQL relational schema adhering to 3NF principles with deterministic keys and foreign key indexes.
- Database connection management module (`storage/database.py`) supporting environment-configured credentials and connection pooling.
- High-throughput batch ingestion pipeline (`scripts/load_jobs_to_postgres.py`) loading `data/normalized/jobs.jsonl` into `companies` and `jobs`.
- Baseline dictionary-based skill tagger (`scripts/extract_seed_skills.py`) to populate `skills` and `job_skills` junction table.
- Analytical reporting script (`scripts/query_analytics.py` + `sql/analytics.sql`) to verify Phase 2 deliverable queries.
- Optional Docker Compose (`docker-compose.yml`) to start a local PostgreSQL container with one command.

**Tech Stack:**
- PostgreSQL (or local Docker container `postgres:16-alpine`)
- Python 3.11+
- `psycopg` (v3 with binary support) or `psycopg2-binary`
- Pydantic v2
- pytest (with mock/in-memory verification)

---

### Task 1: Dependencies and Environment Configuration

**Files:**
- Modify: `requirements.txt` (add `psycopg[binary]>=3.1.18,<4`)
- Modify: `.env.example` (add `DATABASE_URL`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`)
- Create: `docker-compose.yml` (PostgreSQL 16 service for instant zero-config setup)
- Create: `pytest.ini` (ensure `pythonpath = .` so bare `pytest` works seamlessly)

---

### Task 2: PostgreSQL Schema Definition

**Files:**
- Create: `sql/schema.sql`
- Create: `sql/analytics.sql`

**Schema Entities:**
1. `companies` (`company_id`, `name`, `created_at`)
2. `jobs` (`job_id`, `company_id`, `source_job_id`, `source`, `title`, `description`, `description_summary`, `location`, `employment_type`, `department`, `team`, `job_url`, `apply_url`, `salary_text`, `posted_at`, `updated_at`, `collected_at`, `created_at`)
3. `skills` (`skill_id`, `name`, `normalized_name`, `category`)
4. `job_skills` (`job_id`, `skill_id`, `confidence`, composite primary key, FK indexes)

---

### Task 3: Database Connection & Schema Management

**Files:**
- Create: `storage/database.py`
- Create: `tests/test_database.py`

**Capabilities:**
- `get_connection_params()`
- `get_connection()`
- `init_db(schema_path)` to apply DDL safely
- Proper connection closing / context manager pattern

---

### Task 4: Normalized Job Ingestion Pipeline

**Files:**
- Create: `scripts/load_jobs_to_postgres.py`
- Test: `tests/test_ingestion.py`

**Capabilities:**
- Stream `data/normalized/jobs.jsonl` line by line
- Batch insert / upsert companies
- Batch insert / upsert jobs with `ON CONFLICT (job_id) DO UPDATE`
- Detailed batch progress and duration metrics logging

---

### Task 5: Seed Skill Extraction & Tagging

**Files:**
- Create: `scripts/extract_seed_skills.py`
- Test: `tests/test_skill_extraction.py`

**Capabilities:**
- Curated tech skill registry (50+ core software & data skills: Python, SQL, Kafka, Spark, Docker, Kubernetes, AWS, etc.)
- Scan job title and description text
- Populate `skills` and `job_skills` with confidence scores
- Enables Phase 2 query: `"What skills occur most frequently in the collected job postings?"`

---

### Task 6: Analytical Queries & Reporting

**Files:**
- Create: `scripts/query_analytics.py`
- Update: `README.md` with Phase 2 documentation and sample query outputs

**Analytical Queries:**
1. Top 20 most frequent skills across all jobs
2. Top job titles by posting count
3. Company hiring distribution
4. Top skills for specific roles (e.g. "Software Engineer" vs "Data Engineer")
