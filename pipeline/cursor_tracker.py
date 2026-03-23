from __future__ import annotations

import json
from pathlib import Path
from typing import Dict


class CursorTracker:
    def __init__(self, cursor_path: Path) -> None:
        self.cursor_path = cursor_path
        self.cursors: Dict[str, Dict[str, Dict[str, int]]] = {}
        self._load()

    def _load(self) -> None:
        if not self.cursor_path.exists():
            self.cursors = {}
            self.flush()
            return

        with self.cursor_path.open("r", encoding="utf-8-sig") as file_obj:
            loaded = json.load(file_obj)

        self.cursors = {}
        for bucket, source_map in loaded.items():
            if not isinstance(source_map, dict):
                continue
            self.cursors[bucket] = {}
            for source, query_map in source_map.items():
                if not isinstance(query_map, dict):
                    continue
                self.cursors[bucket][source] = {}
                for query, page in query_map.items():
                    try:
                        self.cursors[bucket][source][query] = max(1, int(page))
                    except (TypeError, ValueError):
                        self.cursors[bucket][source][query] = 1

    def get_page(self, bucket: str, source: str, query: str) -> int:
        return self.cursors.get(bucket, {}).get(source, {}).get(query, 1)

    def set_page(self, bucket: str, source: str, query: str, page: int) -> None:
        self.cursors.setdefault(bucket, {}).setdefault(source, {})[query] = max(1, int(page))
        self.flush()

    def flush(self) -> None:
        self.cursor_path.parent.mkdir(parents=True, exist_ok=True)
        with self.cursor_path.open("w", encoding="utf-8") as file_obj:
            json.dump(self.cursors, file_obj, indent=2)
