from __future__ import annotations

import json
from pathlib import Path
from typing import Dict


class ProgressTracker:
    def __init__(self, progress_path: Path) -> None:
        self.progress_path = progress_path
        self.progress: Dict[str, Dict[str, int]] = {}
        self._load()

    def _load(self) -> None:
        if not self.progress_path.exists():
            self.progress = {}
            self.flush()
            return

        with self.progress_path.open("r", encoding="utf-8-sig") as file_obj:
            loaded = json.load(file_obj)

        self.progress = {}
        for bucket, source_map in loaded.items():
            if not isinstance(source_map, dict):
                continue
            self.progress[bucket] = {}
            for source, count in source_map.items():
                try:
                    self.progress[bucket][source] = int(count)
                except (TypeError, ValueError):
                    self.progress[bucket][source] = 0

    def get_source_count(self, bucket: str, source: str) -> int:
        return int(self.progress.get(bucket, {}).get(source, 0))

    def set_source_count(self, bucket: str, source: str, count: int) -> None:
        self.progress.setdefault(bucket, {})[source] = max(0, int(count))
        self.flush()

    def increment_source(self, bucket: str, source: str, amount: int = 1) -> int:
        current = self.get_source_count(bucket, source)
        new_value = current + max(0, int(amount))
        self.progress.setdefault(bucket, {})[source] = new_value
        self.flush()
        return new_value

    def bucket_total(self, bucket: str) -> int:
        return sum(int(v) for v in self.progress.get(bucket, {}).values())

    def flush(self) -> None:
        self.progress_path.parent.mkdir(parents=True, exist_ok=True)
        with self.progress_path.open("w", encoding="utf-8") as file_obj:
            json.dump(self.progress, file_obj, indent=2)
