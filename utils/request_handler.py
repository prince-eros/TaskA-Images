from __future__ import annotations

import time
import requests


class RequestHandler:
    def __init__(self, timeout_seconds: int = 30, max_retries: int = 3):
        self.timeout = timeout_seconds
        self.max_retries = max_retries

        # ✅ REQUIRED USER AGENT
        self.headers = {
            "User-Agent": "IndianCulturalDatasetBot/1.0 (contact: your_email@example.com)"
        }

    def get(self, url: str, stream: bool = False, headers: dict | None = None):
        merged_headers = self.headers.copy()

        if headers:
            merged_headers.update(headers)

        last_exception = None

        for attempt in range(self.max_retries):
            try:
                response = requests.get(
                    url,
                    headers=merged_headers,
                    timeout=self.timeout,
                    stream=stream,
                )
                return response

            except Exception as e:
                last_exception = e
                time.sleep(2 ** attempt)

        raise RuntimeError(f"Request failed after retries: {last_exception}")