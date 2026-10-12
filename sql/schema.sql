-- SkillSync AI - PostgreSQL Database Schema
-- Phase 2: Relational Job Market Intelligence & Skill Storage

-- 1. Companies Table
CREATE TABLE IF NOT EXISTS companies (
    company_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_companies_name ON companies (name);

-- 2. Jobs Table
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
    source_job_id TEXT NOT NULL,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    location TEXT,
    description TEXT,
    description_summary TEXT,
    employment_type TEXT,
    department TEXT,
    team TEXT,
    job_url TEXT,
    apply_url TEXT,
    salary_text TEXT,
    posted_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    collected_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_jobs_source_source_job_id UNIQUE (source, source_job_id)
);

CREATE INDEX IF NOT EXISTS idx_jobs_company_id ON jobs (company_id);
CREATE INDEX IF NOT EXISTS idx_jobs_title ON jobs (title);
CREATE INDEX IF NOT EXISTS idx_jobs_location ON jobs (location);
CREATE INDEX IF NOT EXISTS idx_jobs_posted_at ON jobs (posted_at);

-- 3. Skills Registry Table
CREATE TABLE IF NOT EXISTS skills (
    skill_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    normalized_name TEXT NOT NULL,
    category TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_skills_normalized_name ON skills (normalized_name);
CREATE INDEX IF NOT EXISTS idx_skills_category ON skills (category);

-- 4. Job-Skills Junction Table
CREATE TABLE IF NOT EXISTS job_skills (
    job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
    skill_id BIGINT NOT NULL REFERENCES skills(skill_id) ON DELETE CASCADE,
    confidence DOUBLE PRECISION NOT NULL DEFAULT 1.0 CHECK (confidence >= 0.0 AND confidence <= 1.0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, skill_id)
);

CREATE INDEX IF NOT EXISTS idx_job_skills_skill_id ON job_skills (skill_id);

-- 5. Historical Job Snapshots Table (Phase 4 SCD Tracking)
CREATE TABLE IF NOT EXISTS job_snapshots (
    snapshot_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    location TEXT,
    description_hash TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    change_type TEXT NOT NULL DEFAULT 'initial',
    captured_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_job_snapshots_job_id ON job_snapshots (job_id);
CREATE INDEX IF NOT EXISTS idx_job_snapshots_captured_at ON job_snapshots (captured_at);

-- 6. Pipeline Run-Level Metrics Table (Phase 4 Auditing & Observability)
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stage TEXT NOT NULL,
    source TEXT,
    records_fetched INT NOT NULL DEFAULT 0,
    records_normalized INT NOT NULL DEFAULT 0,
    records_inserted INT NOT NULL DEFAULT 0,
    records_updated INT NOT NULL DEFAULT 0,
    records_duplicate INT NOT NULL DEFAULT 0,
    records_failed INT NOT NULL DEFAULT 0,
    duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'completed',
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_stage ON pipeline_runs (stage);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_created_at ON pipeline_runs (created_at);
