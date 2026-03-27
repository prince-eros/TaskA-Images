from __future__ import annotations

from typing import Any, Dict, List

from sources.base_source import BaseSource


class SmithsonianSource(BaseSource):
    name = "smithsonian"
    default_license = "rights-statement"

    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []

        start = max(page - 1, 0) * per_page
        payload = self.request_handler.get_json(
            "https://api.si.edu/openaccess/api/v1.0/search",
            params={"api_key": self.api_key, "q": query, "start": start, "rows": per_page},
        )

        items: List[Dict[str, Any]] = []
        for row in payload.get("response", {}).get("rows", []):
            content = row.get("content", {})
            media_items = (
                content.get("descriptiveNonRepeating", {})
                .get("online_media", {})
                .get("media", [])
            )
            image_url = ""
            if media_items:
                image_url = media_items[0].get("content") or media_items[0].get("thumbnail", "")
            if not image_url:
                continue

            title = content.get("descriptiveNonRepeating", {}).get("title", {}).get("content", "")
            description = ""
            notes = content.get("freetext", {}).get("notes", [])
            if notes:
                description = notes[0].get("content", "")

            items.append(
                self._item(
                    item_id=str(row.get("id", "")),
                    image_url=image_url,
                    width=0,
                    height=0,
                    title=title,
                    description=description,
                    tags=[query],
                    original_url=row.get("url", ""),
                    page_url=row.get("url", ""),
                )
            )
        return items
