from __future__ import annotations

import importlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List

from pipeline.models import ImageCandidate
from sources.base_source import BaseSource
from utils.request_handler import RequestHandler

LOGGER = logging.getLogger(__name__)

DEFAULT_SOURCES_CONFIG: Dict[str, List[str]] = {
    "enabled_sources": [
        "pexels",
        "pixabay",
        "unsplash",
        "nypl",
        "europeana",
        "wikimedia",
        "smithsonian",
        "internetarchive",
        "bing",
        "opengovernindia",
    ],
    "priority_order": [
        "pexels",
        "pixabay",
        "unsplash",
        "opengovernindia",
        "internetarchive",
        "wikimedia",
        "bing",
        "smithsonian",
        "nypl",
        "europeana",
    ],
}


class SourceManager:
    def __init__(
        self,
        api_keys: Dict[str, str],
        project_root: Path,
        timeout_seconds: int = 30,
        max_retries: int = 3,
    ) -> None:
        self.api_keys = api_keys
        self.project_root = project_root
        self.request_handler = RequestHandler(timeout_seconds=timeout_seconds, max_retries=max_retries)
        self.sources_config_path = project_root / "config" / "sources_config.json"

        self.source_order = self._read_source_order()
        self.sources = self._load_sources()

        # ✅ NEW: tracking
        self.source_failures: Dict[str, int] = {}
        self.source_exhausted: Dict[str, bool] = {}
        self.last_request_time: Dict[str, float] = {}

    # =========================
    # SEARCH
    # =========================
    def search(self, source: str, query: str, page: int, per_page: int) -> List[ImageCandidate]:
        if self.source_exhausted.get(source, False):
            return []

        self._respect_rate_limit(source)

        source_impl = self.sources.get(source)
        if not source_impl:
            raise ValueError(f"Unsupported or disabled source: {source}")

        try:
            raw_items = source_impl.search(query=query, page=page, per_page=per_page)
        except Exception as e:
            LOGGER.warning(f"{source} failed: {e}")
            self._mark_failure(source)
            return []

        if not raw_items:
            self._mark_failure(source)
        else:
            self.source_failures[source] = 0  # reset on success

        candidates: List[ImageCandidate] = []
        for item in raw_items:
            mapped = self._to_candidate(item=item, query=query, source_name=source)
            if mapped:
                candidates.append(mapped)

        return candidates

    # =========================
    # SOURCE ROTATION
    # =========================
    def active_source_names(self) -> List[str]:
        return [s for s in self.sources.keys() if not self.source_exhausted.get(s, False)]

    # =========================
    # FAILURE / EXHAUSTION
    # =========================
    def _mark_failure(self, source: str) -> None:
        self.source_failures[source] = self.source_failures.get(source, 0) + 1

        # ✅ after 3 failures → mark exhausted
        if self.source_failures[source] >= 3:
            LOGGER.warning(f"{source} marked as exhausted")
            self.source_exhausted[source] = True

    # =========================
    # RATE LIMIT
    # =========================
    def _respect_rate_limit(self, source: str) -> None:
        now = time.time()
        last = self.last_request_time.get(source, 0)

        # simple throttle (1 req/sec per source)
        if now - last < 1:
            time.sleep(1 - (now - last))

        self.last_request_time[source] = time.time()

    # =========================
    # API KEY CHECK
    # =========================
    def source_requires_api_key(self, source: str) -> bool:
        source_impl = self.sources.get(source)
        if not source_impl:
            return True
        return bool(getattr(source_impl, "requires_api_key", True))

    def is_source_enabled(self, source: str) -> bool:
        return source in self.sources

    # =========================
    # DOWNLOAD PREP (IMPORTANT)
    # =========================
    def prepare_for_download(self, candidate: ImageCandidate) -> None:
        source_impl = self.sources.get(candidate.source)
        if not source_impl:
            return

        # ✅ CRITICAL: Unsplash tracking happens here
        source_impl.prepare_for_download(
            {
                "id": candidate.source_id,
                "source": candidate.source,
                "download_location": candidate.download_location,
                "image_url": candidate.image_url,
            }
        )

    # =========================
    # CONFIG
    # =========================
    def _read_source_order(self) -> List[str]:
        config_data = DEFAULT_SOURCES_CONFIG
        if self.sources_config_path.exists():
            try:
                config_data = json.loads(self.sources_config_path.read_text(encoding="utf-8"))
            except Exception as exc:
                LOGGER.warning("Failed reading %s: %s. Falling back to defaults.", self.sources_config_path, exc)

        enabled_sources = set(config_data.get("enabled_sources", []))
        priority_order = [str(x).strip().lower() for x in config_data.get("priority_order", [])]

        ordered = [name for name in priority_order if name in enabled_sources]
        leftovers = sorted(enabled_sources - set(ordered))
        return ordered + leftovers

    # =========================
    # LOAD SOURCES
    # =========================
    def _load_sources(self) -> Dict[str, BaseSource]:
        loaded: Dict[str, BaseSource] = {}

        for source_name in self.source_order:
            try:
                module = importlib.import_module(f"sources.{source_name}_source")
            except Exception as exc:
                LOGGER.warning("Source module import failed for %s: %s", source_name, exc)
                continue

            class_name = "".join(part.capitalize() for part in source_name.split("_")) + "Source"
            source_class = getattr(module, class_name, None)

            if source_class is None:
                LOGGER.warning("Expected class %s in sources.%s_source", class_name, source_name)
                continue

            instance = source_class(
                api_key=self.api_keys.get(source_name, ""),
                request_handler=self.request_handler,
            )

            loaded[source_name] = instance

        if not loaded:
            LOGGER.warning("No source modules loaded.")
        else:
            LOGGER.info("Loaded sources: %s", ", ".join(loaded.keys()))

        return loaded

    # =========================
    # MAP TO CANDIDATE
    # =========================
    @staticmethod
    def _to_candidate(item: Dict[str, Any], query: str, source_name: str) -> ImageCandidate | None:
        image_url = str(item.get("image_url", "") or "").strip()
        source_id = str(item.get("id", "") or "").strip()

        if not image_url or not source_id:
            return None

        return ImageCandidate(
            source=source_name,
            query=query,
            image_url=image_url,
            original_url=str(item.get("original_url", "") or ""),
            page_url=str(item.get("page_url", "") or ""),
            source_id=source_id,
            title=str(item.get("title", "") or ""),
            description=str(item.get("description", "") or ""),
            tags=item.get("tags", []) or [],
            width=int(item.get("width") or 0),
            height=int(item.get("height") or 0),
            license=str(item.get("license", "") or ""),
            download_location=str(item.get("download_location", "") or ""),
            alternate_urls=item.get("alternate_urls", {}) or {},
            extra=item.get("extra", {}) or {},
        )