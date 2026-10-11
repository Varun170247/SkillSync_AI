from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class Job(BaseModel):
    model_config = ConfigDict(extra="ignore")

    job_id: str
    source_job_id: str
    source: str
    company: str
    title: str
    location: Optional[str] = None
    description: Optional[str] = None
    description_summary: str
    employment_type: Optional[str] = None
    department: Optional[str] = None
    team: Optional[str] = None
    job_url: Optional[str] = None
    apply_url: Optional[str] = None
    salary_text: Optional[str] = None
    posted_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    collected_at: datetime