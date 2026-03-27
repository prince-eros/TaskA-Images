from __future__ import annotations

from typing import Any, Dict, List

from sources.base_source import BaseSource


class InternetarchiveSource(BaseSource):
    name = "internetarchive"
    default_license = "various-cc"
    requires_api_key = False

    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        """
        Search Internet Archive (archive.org) for images.
        Uses the archive.org API to find digitized materials with images.
        """
        page = max(1, int(page))
        per_page = max(1, min(int(per_page), 50))
        offset = (page - 1) * per_page

        # Internet Archive Advanced Search endpoint
        payload = self.request_handler.get_json(
            "https://archive.org/advancedsearch.php",
            params={
                "q": query,
                "fl": ["identifier", "title", "description", "creator", "date", "licenseurl"],
                "output": "json",
                "rows": per_page,
                "start": offset,
                "mediatype": ["image", "texts"],  # Get digitized materials with images
            },
        )

        items: List[Dict[str, Any]] = []
        for doc in payload.get("response", {}).get("docs", []) or []:
            identifier = str(doc.get("identifier", "")).strip()
            if not identifier:
                continue

            # Construct image URL from Internet Archive
            # Internet Archive stores images in a specific pattern
            image_url = f"https://archive.org/download/{identifier}/page/cover.jpg"

            title = str(doc.get("title", "") or identifier).strip()
            description = str(doc.get("description", "") or "").strip()
            creator = str(doc.get("creator", "") or "").strip()

            # Get license info
            license_url = str(doc.get("licenseurl", "") or "").strip()
            license_name = self._extract_license(license_url)

            items.append(
                self._item(
                    item_id=identifier,
                    image_url=image_url,
                    width=0,
                    height=0,
                    license_name=license_name,
                    title=title,
                    description=description or title,
                    tags=[query],
                    original_url=f"https://archive.org/details/{identifier}",
                    page_url=f"https://archive.org/details/{identifier}",
                    alternate_urls={},
                    extra={
                        "creator": creator,
                        "identifier": identifier,
                    },
                )
            )
        return items

    @staticmethod
    def _extract_license(license_url: str) -> str:
        """Extract license type from Internet Archive license URL."""
        if not license_url:
            return "various-cc"
        if "creativecommons" in license_url.lower():
            if "by-sa" in license_url:
                return "cc-by-sa"
            elif "by" in license_url:
                return "cc-by"
            else:
                return "cc-0"
        elif "publicdomain" in license_url.lower():
            return "public-domain"
        return "various-cc"
