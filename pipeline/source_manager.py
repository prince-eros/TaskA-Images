from __future__ import annotations

import logging
from typing import Dict, List

import requests

from pipeline.models import ImageCandidate


LOGGER = logging.getLogger(__name__)


class SourceManager:
    def __init__(self, api_keys: Dict[str, str], timeout_seconds: int = 30) -> None:
        self.api_keys = api_keys
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()

    def search(self, source: str, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        if source == "pexels":
            return self._search_pexels(query=query, page=page, per_page=per_page)
        if source == "pixabay":
            return self._search_pixabay(query=query, page=page, per_page=per_page)
        if source == "unsplash":
            return self._search_unsplash(query=query, page=page, per_page=per_page)
        if source == "smithsonian":
            return self._search_smithsonian(query=query, page=page, per_page=per_page)
        if source == "nypl":
            return self._search_nypl(query=query, page=page, per_page=per_page)
        if source == "europeana":
            return self._search_europeana(query=query, page=page, per_page=per_page)
        raise ValueError(f"Unsupported source: {source}")

    def _search_pexels(self, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        response = self.session.get(
            "https://api.pexels.com/v1/search",
            params={"query": query, "page": page, "per_page": per_page},
            headers={"Authorization": self.api_keys["pexels"]},
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        photos = payload.get("photos", [])

        candidates: List[ImageCandidate] = []
        for photo in photos:
            src = photo.get("src", {})
            # Prefer high-quality variants that are more likely to satisfy max-dimension constraints.
            image_url = src.get("large2x") or src.get("large") or src.get("original") or src.get("medium")
            if not image_url:
                continue
            candidates.append(
                ImageCandidate(
                    source="pexels",
                    query=query,
                    image_url=image_url,
                    original_url=photo.get("url", ""),
                    page_url=photo.get("url", ""),
                    source_id=str(photo.get("id", "")),
                    title=photo.get("alt", ""),
                    description=photo.get("alt", ""),
                    tags=[query],
                    width=int(photo.get("width") or 0),
                    height=int(photo.get("height") or 0),
                    license="free-commercial",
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
        return candidates

    def _search_pixabay(self, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        response = self.session.get(
            "https://pixabay.com/api/",
            params={
                "key": self.api_keys["pixabay"],
                "q": query,
                "image_type": "photo",
                "per_page": per_page,
                "page": page,
                "safesearch": "true",
            },
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        hits = payload.get("hits", [])

        candidates: List[ImageCandidate] = []
        for hit in hits:
            image_url = hit.get("fullHDURL") or hit.get("largeImageURL") or hit.get("webformatURL")
            if not image_url:
                continue
            raw_tags = hit.get("tags", "")
            tags = [tag.strip() for tag in raw_tags.split(",") if tag.strip()]
            candidates.append(
                ImageCandidate(
                    source="pixabay",
                    query=query,
                    image_url=image_url,
                    original_url=hit.get("pageURL", ""),
                    page_url=hit.get("pageURL", ""),
                    source_id=str(hit.get("id", "")),
                    title=raw_tags,
                    description=raw_tags,
                    tags=tags,
                    width=int(hit.get("imageWidth") or 0),
                    height=int(hit.get("imageHeight") or 0),
                    license="free-commercial",
                    alternate_urls={
                        "preview": hit.get("previewURL", ""),
                        "webformat": hit.get("webformatURL", ""),
                        "large": hit.get("largeImageURL", ""),
                        "fullhd": hit.get("fullHDURL", ""),
                    },
                    extra={"user": hit.get("user", "")},
                )
            )
        return candidates

    def _search_unsplash(self, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        response = self.session.get(
            "https://api.unsplash.com/search/photos",
            params={"query": query, "page": page, "per_page": per_page, "orientation": "landscape"},
            headers={"Authorization": f"Client-ID {self.api_keys['unsplash']}"},
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        results = payload.get("results", [])

        candidates: List[ImageCandidate] = []
        for result in results:
            urls = result.get("urls", {})
            image_url = urls.get("regular") or urls.get("full") or urls.get("raw")
            if not image_url:
                continue
            tags = []
            for item in result.get("tags", []):
                tag_title = item.get("title")
                if tag_title:
                    tags.append(tag_title)
            desc = result.get("description") or result.get("alt_description") or ""
            candidates.append(
                ImageCandidate(
                    source="unsplash",
                    query=query,
                    image_url=image_url,
                    original_url=result.get("links", {}).get("html", ""),
                    page_url=result.get("links", {}).get("html", ""),
                    source_id=str(result.get("id", "")),
                    title=desc,
                    description=desc,
                    tags=tags,
                    width=int(result.get("width") or 0),
                    height=int(result.get("height") or 0),
                    license="unsplash-license",
                    alternate_urls={
                        "thumb": urls.get("thumb", ""),
                        "small": urls.get("small", ""),
                        "regular": urls.get("regular", ""),
                        "full": urls.get("full", ""),
                        "raw": urls.get("raw", ""),
                    },
                    extra={"user": result.get("user", {}).get("name", "")},
                )
            )
        return candidates

    def _search_smithsonian(self, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        start = max(page - 1, 0) * per_page
        response = self.session.get(
            "https://api.si.edu/openaccess/api/v1.0/search",
            params={"api_key": self.api_keys["smithsonian"], "q": query, "start": start, "rows": per_page},
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("response", {}).get("rows", [])

        candidates: List[ImageCandidate] = []
        for row in rows:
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
            candidates.append(
                ImageCandidate(
                    source="smithsonian",
                    query=query,
                    image_url=image_url,
                    original_url=row.get("url", ""),
                    page_url=row.get("url", ""),
                    source_id=str(row.get("id", "")),
                    title=title,
                    description=description,
                    tags=[query],
                    width=0,
                    height=0,
                    license="rights-statement",
                )
            )
        return candidates

    def _search_nypl(self, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        headers = {"Accept": "application/json"}
        if self.api_keys.get("nypl"):
            headers["Authorization"] = f"Token token={self.api_keys['nypl']}"

        response = self.session.get(
            "https://api.repo.nypl.org/api/v2/search.json",
            params={"q": query, "page": page, "per_page": per_page},
            headers=headers,
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()

        docs = payload.get("response", {}).get("docs", [])
        candidates: List[ImageCandidate] = []
        for doc in docs:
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
            candidates.append(
                ImageCandidate(
                    source="nypl",
                    query=query,
                    image_url=image_url,
                    original_url=doc.get("uuid", ""),
                    page_url=doc.get("uuid", ""),
                    source_id=str(doc.get("uuid", "")),
                    title=title,
                    description=title,
                    tags=[query],
                    width=0,
                    height=0,
                    license="rights-statement",
                )
            )
        return candidates

    def _search_europeana(self, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        response = self.session.get(
            "https://api.europeana.eu/record/v2/search.json",
            params={
                "wskey": self.api_keys["europeana"],
                "query": query,
                "start": max(page - 1, 0) * per_page + 1,
                "rows": per_page,
                "media": "true",
            },
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items", [])

        candidates: List[ImageCandidate] = []
        for item in items:
            edm_preview = item.get("edmPreview", [])
            image_url = edm_preview[0] if edm_preview else ""
            if not image_url:
                continue
            title_values = item.get("title", [])
            title = title_values[0] if title_values else ""
            rights_values = item.get("rights", [])
            candidates.append(
                ImageCandidate(
                    source="europeana",
                    query=query,
                    image_url=image_url,
                    original_url=item.get("guid", ""),
                    page_url=item.get("guid", ""),
                    source_id=str(item.get("id", "")),
                    title=title,
                    description=title,
                    tags=[query],
                    width=0,
                    height=0,
                    license=rights_values[0] if rights_values else "cc-or-rights-statement",
                )
            )
        return candidates
