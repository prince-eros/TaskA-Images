from __future__ import annotations

from typing import Any, Dict, List

from sources.base_source import BaseSource


class PexelsSource(BaseSource):
    name = "pexels"
    default_license = "free-commercial"

    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []

        payload = self.request_handler.get_json(
            "https://api.pexels.com/v1/search",
            params={"query": query, "page": page, "per_page": per_page},
            headers={"Authorization": self.api_key},
        )

        items: List[Dict[str, Any]] = []
        for photo in payload.get("photos", []):
            src = photo.get("src", {})
            image_url = src.get("large2x") or src.get("large") or src.get("original") or src.get("medium")
            if not image_url:
                continue
            items.append(
                self._item(
                    item_id=str(photo.get("id", "")),
                    image_url=image_url,
                    width=photo.get("width"),
                    height=photo.get("height"),
                    title=photo.get("alt", ""),
                    description=photo.get("alt", ""),
                    tags=[query],
                    original_url=photo.get("url", ""),
                    page_url=photo.get("url", ""),
                    alternate_urls={
                        "tiny": src.get("tiny", ""),
                        "small": src.get("small", ""),
                        "medium": src.get("medium", ""),
                        "large": src.get("large", ""),
                        "large2x": src.get("large2x", ""),
                        "original": src.get("original", ""),
                    },
                    extra={"photographer": photo.get("photographer", "")},
                )
            )
        return items
