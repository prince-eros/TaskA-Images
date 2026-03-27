from __future__ import annotations

from typing import Any, Dict, List

from sources.base_source import BaseSource


class PixabaySource(BaseSource):
    name = "pixabay"
    default_license = "free-commercial"

    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []

        payload = self.request_handler.get_json(
            "https://pixabay.com/api/",
            params={
                "key": self.api_key,
                "q": query,
                "image_type": "photo",
                "per_page": per_page,
                "page": page,
                "safesearch": "true",
            },
        )

        items: List[Dict[str, Any]] = []
        for hit in payload.get("hits", []):
            image_url = hit.get("fullHDURL") or hit.get("largeImageURL") or hit.get("webformatURL")
            if not image_url:
                continue
            raw_tags = hit.get("tags", "")
            tags = [tag.strip() for tag in raw_tags.split(",") if tag.strip()]
            items.append(
                self._item(
                    item_id=str(hit.get("id", "")),
                    image_url=image_url,
                    width=hit.get("imageWidth"),
                    height=hit.get("imageHeight"),
                    title=raw_tags,
                    description=raw_tags,
                    tags=tags,
                    original_url=hit.get("pageURL", ""),
                    page_url=hit.get("pageURL", ""),
                    alternate_urls={
                        "preview": hit.get("previewURL", ""),
                        "webformat": hit.get("webformatURL", ""),
                        "large": hit.get("largeImageURL", ""),
                        "fullhd": hit.get("fullHDURL", ""),
                    },
                    extra={"user": hit.get("user", "")},
                )
            )
        return items
