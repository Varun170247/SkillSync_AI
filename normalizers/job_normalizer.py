from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any, Iterable

from models.job import Job


import html


def _text(value: Any, max_len: int = 1200) -> str | None:
    if value is None:
        return None
    val_str = str(value)
    # Remove script and style tags completely
    val_str = re.sub(r"<style.*?</style>", " ", val_str, flags=re.DOTALL | re.IGNORECASE)
    val_str = re.sub(r"<script.*?</script>", " ", val_str, flags=re.DOTALL | re.IGNORECASE)
    # Strip remaining HTML tags
    text = re.sub(r"<[^>]+>", " ", val_str)
    # Unescape HTML entities
    text = html.unescape(text)
    # Collapse excess whitespace
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return None
    return cleaned[:max_len] if len(cleaned) > max_len else cleaned


def _summary(description: str | None, title: str, company: str) -> str:
    if not description:
        return f"{title} role at {company}."
    sentences = re.split(r"(?<=[.!?])\s+", description)
    summary = " ".join(sentences[:2]).strip()
    if len(summary) > 320:
        summary = summary[:317].rsplit(" ", 1)[0] + "..."
    return summary or f"{title} role at {company}."


def _date(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _job_id(source: str, source_job_id: str) -> str:
    return hashlib.sha256(f"{source}:{source_job_id}".encode()).hexdigest()


def normalize_greenhouse(payload: dict[str, Any], company: str, collected_at: str) -> list[Job]:
    normalized = []
    for item in payload.get("jobs", []):
        departments = item.get("departments") or []
        title = item.get("title", "")
        description = _text(item.get("content"))
        normalized.append(Job(
            job_id=_job_id("greenhouse", str(item["id"])), source_job_id=str(item["id"]), source="greenhouse",
            company=company, title=title, location=(item.get("location") or {}).get("name"),
            description=description, description_summary=_summary(description, title, company),
            department=departments[0].get("name") if departments else None,
            job_url=item.get("absolute_url"), apply_url=item.get("absolute_url"),
            posted_at=_date(item.get("updated_at")), updated_at=_date(item.get("updated_at")), collected_at=collected_at,
        ))
    return normalized


def normalize_lever(payload: list[dict[str, Any]], company: str, collected_at: str) -> list[Job]:
    normalized = []
    for item in payload:
        categories = item.get("categories") or {}
        lists = item.get("lists") or []
        salary = next((_text(entry.get("content")) for entry in lists if "salary" in entry.get("text", "").lower()), None)
        title = item.get("text", "")
        description = _text(item.get("description"))
        normalized.append(Job(
            job_id=_job_id("lever", str(item["id"])), source_job_id=str(item["id"]), source="lever",
            company=company, title=title, location=categories.get("location"),
            description=description, description_summary=_summary(description, title, company),
            employment_type=categories.get("commitment"),
            department=categories.get("department"), team=categories.get("team"),
            job_url=item.get("hostedUrl"), apply_url=item.get("applyUrl"), salary_text=salary,
            collected_at=collected_at,
        ))
    return normalized


def normalize_scraped(payload: dict[str, Any], company: str, collected_at: str) -> list[Job]:
    normalized = []
    for item in payload.get("jobs", []):
        source_id = str(item.get("source_job_id") or "")
        title = item.get("title", "")
        description = _text(item.get("description"))
        posted_at = _date(item.get("posted_at"))
        normalized.append(Job(
            job_id=_job_id("scraped", source_id),
            source_job_id=source_id,
            source="scraped",
            company=company,
            title=title,
            location=item.get("location"),
            description=description,
            description_summary=_summary(description, title, company),
            employment_type=item.get("employment_type"),
            department=item.get("department"),
            job_url=item.get("url"),
            apply_url=item.get("url"),
            posted_at=posted_at,
            collected_at=collected_at,
        ))
    return normalized


def normalize_muse(payload: dict[str, Any], company: str | None, collected_at: str) -> list[Job]:
    normalized = []
    for item in payload.get("results", []):
        jid = str(item.get("id", ""))
        if not jid:
            continue
        title = item.get("name", "")
        cname = (item.get("company") or {}).get("name") or company or "Unknown"
        desc = _text(item.get("contents"))
        locs = item.get("locations") or []
        loc = locs[0].get("name") if locs else None
        cats = item.get("categories") or []
        dept = cats[0].get("name") if cats else None
        landing = (item.get("refs") or {}).get("landing_page")
        posted = _date(item.get("publication_date"))
        normalized.append(Job(
            job_id=_job_id("muse", jid),
            source_job_id=jid,
            source="muse",
            company=cname,
            title=title,
            location=loc,
            description=desc,
            description_summary=_summary(desc, title, cname),
            department=dept,
            job_url=landing,
            apply_url=landing,
            posted_at=posted,
            collected_at=collected_at,
        ))
    return normalized


def deduplicate(jobs: Iterable[Job]) -> list[Job]:
    unique: dict[tuple[str, str], Job] = {}
    for job in jobs:
        unique[(job.source, job.source_job_id)] = job
    return list(unique.values())