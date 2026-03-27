from __future__ import annotations

from typing import Any, Dict, List

from sources.base_source import BaseSource


class EuropeanaSource(BaseSource):
    name = "europeana"
    default_license = "cc-or-rights-statement"

    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        if not self.api_key:
            return []

        payload = self.request_handler.get_json(
            "https://api.europeana.eu/record/v2/search.json",
            params={
                "wskey": self.api_key,
                "query": query,
                "start": max(page - 1, 0) * per_page + 1,
                "rows": per_page,
                "media": "true",
            },
        )

        items: List[Dict[str, Any]] = []
        for item in payload.get("items", []):
            previews = item.get("edmPreview", [])
            image_url = previews[0] if previews else ""
            if not image_url:
                continue

            title_values = item.get("title", [])
            title = title_values[0] if title_values else ""
            rights_values = item.get("rights", [])
            items.append(
                self._item(
                    item_id=str(item.get("id", "")),
                    image_url=image_url,
                    width=0,
                    height=0,
                    license_name=rights_values[0] if rights_values else self.default_license,
                    title=title,
                    description=title,
                    tags=[query],
                    original_url=item.get("guid", ""),
                    page_url=item.get("guid", ""),
                )
            )
        return items
