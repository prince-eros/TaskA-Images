from __future__ import annotations

from typing import List
from pathlib import Path

from sources.base_source import BaseSource
from utils.request_handler import RequestHandler
from pipeline.models import ImageCandidate


class UnsplashSource(BaseSource):
    BASE_URL = "https://api.unsplash.com/search/photos"

    def __init__(self, api_key: str):
        super().__init__("unsplash")
        self.api_key = api_key
        self.request_handler = RequestHandler()

    def search(self, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        params = {
            "query": query,
            "page": page,
            "per_page": per_page,
            "client_id": self.api_key,
        }

        response = self.request_handler.get(self.BASE_URL, headers=None)
        response = self.request_handler.get(
            self.BASE_URL + f"?query={query}&page={page}&per_page={per_page}&client_id={self.api_key}"
        )

        data = response.json()

        results = []

        for item in data.get("results", []):
            image_url = item["urls"].get("regular")
            photo_id = item.get("id")

            if not image_url or not photo_id:
                continue

            # ✅ IMPORTANT: Trigger download tracking
            self._trigger_download(photo_id)

            results.append(
                ImageCandidate(
                    image_url=image_url,
                    source="unsplash",
                    metadata={
                        "id": photo_id,
                        "description": item.get("description"),
                        "alt_description": item.get("alt_description"),
                        "author": item.get("user", {}).get("name"),
                    },
                )
            )

        return results

    # -------------------------
    # ✅ REQUIRED BY UNSPLASH
    # -------------------------
    def _trigger_download(self, photo_id: str):
        download_url = f"https://api.unsplash.com/photos/{photo_id}/download?client_id={self.api_key}"

        try:
            self.request_handler.get(download_url)
        except Exception:
            pass  # do not break pipeline if tracking fails