from __future__ import annotations

import time
from typing import Any

import requests


class HttpClient:
    def __init__(self, timeout: float = 30, retries: int = 3, backoff: float = 1.0) -> None:
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "job-market-intelligence/1.0"})

    def get(self, url: str, params: dict[str, Any] | None = None) -> requests.Response:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
                if response.status_code >= 500 and attempt < self.retries:
                    time.sleep(self.backoff * (2**attempt))
                    continue
                response.raise_for_status()
                return response
            except requests.RequestException as error:
                last_error = error
                if attempt >= self.retries:
                    break
                time.sleep(self.backoff * (2**attempt))
        raise RuntimeError(f"GET {url} failed after {self.retries + 1} attempts") from last_error

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        return self.get(url, params=params).json()

    def get_html(self, url: str, params: dict[str, Any] | None = None) -> str:
        return self.get(url, params=params).text