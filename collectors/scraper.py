from __future__ import annotations

import hashlib
import json
import re
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from collectors.base import BaseCollector


class WebScraperCollector(BaseCollector):
    """Collector for HTML-based job listings using BeautifulSoup."""
    source = "scraped"

    def collect(self, company: dict[str, Any]) -> dict[str, Any]:
        url = company["career_url"]
        html = self.http_client.get_html(url)
        parsed_jobs = self.parse_html(html, base_url=url, company_name=company["name"])
        self.logger.info("Scraped %s jobs for %s from %s", len(parsed_jobs), company["name"], url)
        return {
            "company": company["name"],
            "url": url,
            "raw_html": html,
            "jobs": parsed_jobs,
        }

    def parse_html(self, html: str, base_url: str, company_name: str) -> list[dict[str, Any]]:
        soup = BeautifulSoup(html, "html.parser")
        jobs: list[dict[str, Any]] = []

        # 1. Attempt to parse schema.org JobPosting JSON-LD (used by modern career pages)
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if isinstance(item, dict) and item.get("@type") == "JobPosting":
                        job_id = str(item.get("identifier") or hashlib.sha256(item.get("title", "").encode()).hexdigest()[:16])
                        loc = item.get("jobLocation")
                        location_name = None
                        if isinstance(loc, dict):
                            address = loc.get("address")
                            if isinstance(address, dict):
                                location_name = address.get("addressLocality") or address.get("addressRegion")
                            elif isinstance(address, str):
                                location_name = address
                        jobs.append({
                            "source_job_id": job_id,
                            "title": item.get("title", ""),
                            "url": item.get("url") or base_url,
                            "location": location_name,
                            "employment_type": item.get("employmentType"),
                            "description": item.get("description"),
                            "department": item.get("occupationalCategory"),
                            "posted_at": item.get("datePosted"),
                        })
            except Exception:
                continue

        if jobs:
            return jobs

        # 2. Heuristic DOM parsing for HTML career listings
        # Look for job links or containers with keywords like job, position, career, role
        job_elements = soup.select(
            "li.job-listing, div.job-listing, article.job, div.posting, "
            "div.job-post, tr.job, div[data-job-id], a.job-link, "
            "li.new-listing-container, div.new-listing"
        )

        if not job_elements:
            # Fallback: find all links whose href includes job, career, or position keywords
            links = soup.find_all("a", href=re.compile(r"/(remote-jobs|jobs?|careers?|positions?|openings?)/", re.I))
            job_elements = [
                l for l in links 
                if not any(x in str(l.get("href", "")).lower() for x in ("find-your-plan", "post-a-job", "subscribe", "pricing"))
            ]

        for idx, el in enumerate(job_elements):
            link_tag = el if el.name == "a" else el.find("a")
            href = link_tag.get("href") if link_tag else None
            abs_url = urljoin(base_url, href) if href else base_url

            title_tag = el.find(["h1", "h2", "h3", "h4", "h5", "strong"]) or link_tag or el
            title = title_tag.get_text(strip=True) if title_tag else f"Role {idx+1}"

            # Filter out non-job navigation links
            if not title or len(title) > 120 or title.lower() in ("careers", "jobs", "all jobs", "apply", "learn more"):
                continue

            # Extract location if present
            location = None
            loc_el = el.find(class_=re.compile(r"location|city|remote", re.I))
            if loc_el:
                location = loc_el.get_text(strip=True)

            # Extract department/category if present
            department = None
            dept_el = el.find(class_=re.compile(r"department|team|category", re.I))
            if dept_el:
                department = dept_el.get_text(strip=True)

            # Description snippet
            desc_el = el.find(class_=re.compile(r"description|summary|snippet", re.I))
            desc = desc_el.get_text(strip=True) if desc_el else el.get_text(separator=" ", strip=True)

            # Deterministic source job ID based on URL or title
            source_job_id = re.sub(r"[^a-zA-Z0-9_-]", "", href or title).strip("_-") or f"scraped_{idx+1}"
            if len(source_job_id) > 64:
                source_job_id = hashlib.sha256(source_job_id.encode()).hexdigest()[:24]

            jobs.append({
                "source_job_id": source_job_id,
                "title": title,
                "url": abs_url,
                "location": location,
                "department": department,
                "description": desc,
            })

        return jobs
