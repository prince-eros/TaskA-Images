from __future__ import annotations

from typing import Any, Dict, List

from sources.base_source import BaseSource
from utils.request_handler import RequestHandler


class WikimediaSource(BaseSource):
    name = "wikimedia"
    default_license = "wikimedia-commons"
    requires_api_key = False

    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        page = max(1, int(page))
        per_page = max(1, min(int(per_page), 50))

        payload = self.request_handler.get_json(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "generator": "search",
                "gsrsearch": query,
                "gsrnamespace": "6",
                "gsrlimit": per_page,
                "gsroffset": max(0, (page - 1) * per_page),
                "prop": "imageinfo|info",
                "iiprop": "url|size|mime|extmetadata",
                "inprop": "url",
            },
        )

        items: List[Dict[str, Any]] = []
        for page_item in payload.get("query", {}).get("pages", []) or []:
            image_info = page_item.get("imageinfo") or []
            if not image_info:
                continue
            
            info = image_info[0]
            image_url = str(info.get("url", "") or "")
            if not image_url:
                continue

            extmetadata = info.get("extmetadata") or {}
            license_name = self._extract_license(extmetadata) or self.default_license
            title = str(page_item.get("title", "") or "")
            page_url = str(page_item.get("fullurl", "") or "")

            items.append(
                self._item(
                    item_id=str(page_item.get("pageid", "") or page_item.get("title", "")),
                    image_url=image_url,
                    width=info.get("width", 0),
                    height=info.get("height", 0),
                    license_name=license_name,
                    title=title,
                    description=title,
                    tags=[query],
                    original_url=page_url,
                    page_url=page_url,
                    alternate_urls={
                        "thumb": str(info.get("thumburl", "") or ""),
                    },
                    extra={
                        "mime": str(info.get("mime", "") or ""),
                    },
                )
            )
        return items

    @staticmethod
    def _extract_license(extmetadata: Dict[str, Any]) -> str:
        for key in ["LicenseShortName", "UsageTerms", "License"]:
            value = extmetadata.get(key, {})
            if isinstance(value, dict):
                text = str(value.get("value", "") or "").strip()
                if text:
                    return text
        return ""
