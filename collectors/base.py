from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any


class BaseCollector(ABC):
	source: str

	def __init__(self, http_client: Any, logger: Any) -> None:
		self.http_client = http_client
		self.logger = logger

	@abstractmethod
	def collect(self, company: dict[str, Any]) -> Any:
		"""Collect and return the provider's complete response payload."""

	@staticmethod
	def collected_at() -> str:
		return datetime.now(timezone.utc).isoformat()
