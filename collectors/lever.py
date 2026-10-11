from __future__ import annotations

from typing import Any

from collectors.base import BaseCollector


class LeverCollector(BaseCollector):
	source = "lever"
	base_url = "https://api.lever.co/v0/postings"

	def collect(self, company: dict[str, Any]) -> list[dict[str, Any]]:
		site = company["site"]
		payload = self.http_client.get_json(f"{self.base_url}/{site}", params={"mode": "json"})
		self.logger.info("Collected %s Lever jobs for %s", len(payload), company["name"])
		return payload
