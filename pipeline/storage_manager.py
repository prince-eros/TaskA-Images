from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Dict

from PIL import Image

from pipeline.config import BUCKETS


class StorageManager:
    def __init__(self, project_root: Path, bucket_labels: Dict[str, str], accepted_extension: str = ".jpg") -> None:
        self.project_root = project_root
        self.bucket_labels = bucket_labels
        self.accepted_extension = accepted_extension

        self.raw_root = project_root / "raw_downloads"
        self.processed_root = project_root / "processed"
        self.sorted_root = project_root / "indian_cultural_sorted"
        self.rejected_root = project_root / "rejected"
        self.counter_path = self.processed_root / "id_counters.json"

        self._counters: Dict[str, int] = {}

    def initialize(self) -> None:
        self.raw_root.mkdir(parents=True, exist_ok=True)
        self.processed_root.mkdir(parents=True, exist_ok=True)
        self.sorted_root.mkdir(parents=True, exist_ok=True)
        self.rejected_root.mkdir(parents=True, exist_ok=True)

        for bucket in BUCKETS:
            bucket_dir = self.sorted_root / self.bucket_labels[bucket]
            bucket_dir.mkdir(parents=True, exist_ok=True)
            for tier in ["256", "512", "1024", "2048"]:
                (bucket_dir / tier).mkdir(parents=True, exist_ok=True)

        self._load_counters()

    def raw_download_path(self, source: str, bucket: str, source_id: str) -> Path:
        cleaned_id = re.sub(r"[^a-zA-Z0-9_-]", "_", source_id)[:100] or "unknown"
        return self.raw_root / source / bucket / cleaned_id

    def reserve_image_stem(self, bucket: str) -> str:
        current = self._counters.get(bucket, 0)
        while True:
            current += 1
            stem = f"image_{current:04d}"
            if not self._stem_exists(bucket, stem):
                self._counters[bucket] = current
                self._save_counters()
                return stem

    def save_accepted(self, raw_path: Path, bucket: str, tier: str, image_stem: str) -> Path:
        output_path = self.sorted_root / self.bucket_labels[bucket] / tier / f"{image_stem}{self.accepted_extension}"
        self._convert_to_jpg(raw_path, output_path)

        processed_path = self.processed_root / "accepted" / bucket / tier / f"{image_stem}{self.accepted_extension}"
        processed_path.parent.mkdir(parents=True, exist_ok=True)
        self._convert_to_jpg(raw_path, processed_path)
        return output_path

    def save_rejected(self, raw_path: Path, reason: str, source: str, bucket: str, source_id: str) -> Path:
        cleaned_reason = re.sub(r"[^a-zA-Z0-9_-]", "_", reason)[:40] or "rejected"
        cleaned_id = re.sub(r"[^a-zA-Z0-9_-]", "_", source_id)[:80] or "unknown"
        jpg_name = f"{source}_{bucket}_{cleaned_id}_{cleaned_reason}.jpg"

        rejected_path = self.rejected_root / jpg_name
        processed_path = self.processed_root / "rejected" / jpg_name

        try:
            self._convert_to_jpg(raw_path, rejected_path)
            processed_path.parent.mkdir(parents=True, exist_ok=True)
            self._convert_to_jpg(raw_path, processed_path)
        except Exception:
            raw_ext = raw_path.suffix if raw_path.suffix else ".bin"
            raw_name = f"{source}_{bucket}_{cleaned_id}_{cleaned_reason}{raw_ext}"
            rejected_path = self.rejected_root / raw_name
            processed_path = self.processed_root / "rejected" / raw_name
            rejected_path.parent.mkdir(parents=True, exist_ok=True)
            processed_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(raw_path, rejected_path)
            shutil.copy2(raw_path, processed_path)

        return rejected_path

    def _load_counters(self) -> None:
        if self.counter_path.exists():
            with self.counter_path.open("r", encoding="utf-8") as file_obj:
                self._counters = json.load(file_obj)
        else:
            self._counters = {bucket: self._scan_existing_max(bucket) for bucket in BUCKETS}
            self._save_counters()

    def _save_counters(self) -> None:
        self.counter_path.parent.mkdir(parents=True, exist_ok=True)
        with self.counter_path.open("w", encoding="utf-8") as file_obj:
            json.dump(self._counters, file_obj, indent=2)

    def _scan_existing_max(self, bucket: str) -> int:
        max_id = 0
        bucket_path = self.sorted_root / self.bucket_labels[bucket]
        if not bucket_path.exists():
            return max_id
        for image_file in bucket_path.rglob("image_*.jpg"):
            match = re.search(r"image_(\d{4})\.jpg$", image_file.name)
            if match:
                max_id = max(max_id, int(match.group(1)))
        return max_id

    def _stem_exists(self, bucket: str, stem: str) -> bool:
        bucket_path = self.sorted_root / self.bucket_labels[bucket]
        if not bucket_path.exists():
            return False
        return any(bucket_path.rglob(f"{stem}.jpg"))

    @staticmethod
    def _convert_to_jpg(input_path: Path, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(input_path) as image:
            image.convert("RGB").save(output_path, format="JPEG", quality=95, optimize=True)
