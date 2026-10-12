from __future__ import annotations

from typing import Any

from collectors.base import BaseCollector


class MuseCollector(BaseCollector):
    source = "muse"
    base_url = "https://www.themuse.com/api/public/jobs"

    def collect(self, query: dict[str, Any]) -> dict[str, Any]:
        """
        Fetch a page of jobs from The Muse public API.
        query can include 'page', 'category', etc.
        """
        page = query.get("page", 1)
        params = {"page": page}
        if "category" in query:
            params["category"] = query["category"]

        payload = self.http_client.get_json(self.base_url, params=params)
        results = payload.get("results", [])
        self.logger.info("Collected %s The Muse jobs (page %s)", len(results), page)
        return payload
