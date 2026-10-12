from __future__ import annotations

from typing import Any

from collectors.base import BaseCollector


class LeverCollector(BaseCollector):
	source = "lever"
	base_url = "https://api.lever.co/v0/postings"

	def collect(self, company: dict[str, Any], page_limit: int = 100) -> list[dict[str, Any]]:
		site = company["site"]
		all_jobs: list[dict[str, Any]] = []
		skip = 0
		max_pages = 20

		for _ in range(max_pages):
			params: dict[str, Any] = {"mode": "json", "limit": page_limit, "skip": skip}
			batch = self.http_client.get_json(f"{self.base_url}/{site}", params=params)
			if not isinstance(batch, list) or not batch:
				break
			all_jobs.extend(batch)
			if len(batch) < page_limit:
				break
			skip += len(batch)

		self.logger.info("Collected %s Lever jobs for %s", len(all_jobs), company["name"])
		return all_jobs
