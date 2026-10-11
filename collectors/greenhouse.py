from __future__ import annotations

from typing import Any

from collectors.base import BaseCollector


class GreenhouseCollector(BaseCollector):
	source = "greenhouse"
	base_url = "https://boards-api.greenhouse.io/v1/boards"

	def collect(self, company: dict[str, Any]) -> dict[str, Any]:
		token = company["board_token"]
		payload = self.http_client.get_json(f"{self.base_url}/{token}/jobs", params={"content": "true"})
		self.logger.info("Collected %s Greenhouse jobs for %s", len(payload.get("jobs", [])), company["name"])
		return payload
