from __future__ import annotations

from typing import Any, Dict, List

from sources.base_source import BaseSource


class OpengovernindiaSource(BaseSource):
    """
    Source for Open Government of India data and images.
    Uses public APIs from government digitization initiatives.
    Focuses on Indian cultural, historical, and heritage images.
    """
    name = "opengovernindia"
    default_license = "ogl-india"  # Open Government Licence - India
    requires_api_key = False

    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        """
        Search Open Government of India's digitized collections.
        This includes heritage sites, museums, and cultural institutions.
        """
        page = max(1, int(page))
        per_page = max(1, min(int(per_page), 50))
        offset = (page - 1) * per_page

        items: List[Dict[str, Any]] = []

        # Try multiple Indian government and public archive sources
        items.extend(self._search_sahapedia(query, page, per_page))
        items.extend(self._search_ndli(query, page, per_page))
        items.extend(self._search_gov_india(query, page, per_page))

        return items[:per_page]

    def _search_sahapedia(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        """Search Sahapedia (Indian Heritage Portal)."""
        items: List[Dict[str, Any]] = []
        
        try:
            # Sahapedia is a heritage portal with Indian cultural content
            payload = self.request_handler.get_json(
                "https://sahapedia.org/api/search/",
                params={
                    "q": query,
                    "page": page,
                    "limit": per_page,
                    "type": "image",
                },
            )

            for item in payload.get("results", []) or []:
                image_url = item.get("image_url") or item.get("thumbnail")
                if not image_url:
                    continue

                items.append(
                    self._item(
                        item_id=str(item.get("id", "")),
                        image_url=image_url,
                        width=item.get("width", 0),
                        height=item.get("height", 0),
                        license_name="sahapedia-cc-by",
                        title=item.get("title", ""),
                        description=item.get("description", item.get("title", "")),
                        tags=[query],
                        original_url=item.get("url", ""),
                        page_url=item.get("url", ""),
                        extra={"heritage_category": item.get("category", "")},
                    )
                )
        except Exception:
            pass

        return items

    def _search_ndli(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        """Search NDLI (National Digital Library of India)."""
        items: List[Dict[str, Any]] = []
        
        try:
            # NDLI (National Digital Library of India) - comprehensive digital library
            payload = self.request_handler.get_json(
                "https://ndli.org/api/search",
                params={
                    "q": query,
                    "page": page,
                    "rows": per_page,
                    "media": "image",
                },
            )

            for doc in payload.get("response", {}).get("docs", []) or []:
                # NDLI returns metadata, construct image URL from document ID
                doc_id = str(doc.get("id", ""))
                if not doc_id:
                    continue

                # NDLI image URL pattern
                image_url = f"https://ndli.org/api/pdf/{doc_id}/page/1/image"

                items.append(
                    self._item(
                        item_id=doc_id,
                        image_url=image_url,
                        width=0,
                        height=0,
                        license_name=self.default_license,
                        title=str(doc.get("title", "") or doc_id),
                        description=str(doc.get("description", "") or doc.get("title", "")),
                        tags=[query],
                        original_url=f"https://ndli.org/details/{doc_id}",
                        page_url=f"https://ndli.org/details/{doc_id}",
                        extra={
                            "source_library": str(doc.get("source_library", "")),
                            "year": str(doc.get("year", "")),
                        },
                    )
                )
        except Exception:
            pass

        return items

    def _search_gov_india(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        """Search Open Government Data Platform - India (data.gov.in)."""
        items: List[Dict[str, Any]] = []
        
        try:
            # data.gov.in - Open Government Data Platform
            payload = self.request_handler.get_json(
                "https://api.data.gov.in/resource/search",
                params={
                    "query": query,
                    "page": page,
                    "limit": per_page,
                    "api-key": "",  # Using free/public access
                },
            )

            for result in payload.get("results", []) or []:
                # data.gov.in typically hosts datasets and documents
                # Extract image URLs if available
                resources = result.get("resources", [])
                for resource in resources:
                    if "image" not in resource.get("format", "").lower():
                        continue

                    image_url = resource.get("url", "")
                    if not image_url:
                        continue

                    items.append(
                        self._item(
                            item_id=resource.get("id", str(result.get("id", ""))),
                            image_url=image_url,
                            width=0,
                            height=0,
                            license_name=self.default_license,
                            title=result.get("title", ""),
                            description=result.get("description", ""),
                            tags=[query],
                            original_url=result.get("url", ""),
                            page_url=result.get("url", ""),
                            extra={"organization": result.get("organization", "")},
                        )
                    )
        except Exception:
            pass

        return items
