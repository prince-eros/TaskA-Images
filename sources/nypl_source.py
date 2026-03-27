from __future__ import annotations

from typing import Any, Dict, List

from sources.base_source import BaseSource


class NyplSource(BaseSource):
    name = "nypl"
    default_license = "rights-statement"

    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Token token={self.api_key}"

        payload = self.request_handler.get_json(
            "https://api.repo.nypl.org/api/v2/search.json",
            params={"q": query, "page": page, "per_page": per_page},
            headers=headers,
        )

        items: List[Dict[str, Any]] = []
        for doc in payload.get("response", {}).get("docs", []):
            capture = doc.get("capture", [])
            image_url = ""
            if capture:
                image_url = capture[0]
            elif doc.get("imageID"):
                image_url = f"https://iiif.nypl.org/iiif/2/{doc.get('imageID')}/full/full/0/default.jpg"
            if not image_url:
                continue

            title_values = doc.get("title", [])
            title = title_values[0] if title_values else ""
            uuid = str(doc.get("uuid", ""))
            items.append(
                self._item(
                    item_id=uuid,
                    image_url=image_url,
                    width=0,
                    height=0,
                    title=title,
                    description=title,
                    tags=[query],
                    original_url=uuid,
                    page_url=uuid,
                )
            )
        return items
