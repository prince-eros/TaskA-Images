from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional, Tuple


class StorageManager:
    def __init__(self, project_root: Path):
        self.project_root = project_root

        self.raw_root = project_root / "raw_downloads"
        self.sorted_root = project_root / "indian_cultural_sorted"
        self.rejected_root = project_root / "rejected"

        self.hash_file = project_root / "processed" / "image_hashes.txt"

        self.seen_hashes = set()

    # -------------------------
    # INIT
    # -------------------------
    def initialize(self):
        self.raw_root.mkdir(parents=True, exist_ok=True)
        self.sorted_root.mkdir(parents=True, exist_ok=True)
        self.rejected_root.mkdir(parents=True, exist_ok=True)

        self.hash_file.parent.mkdir(parents=True, exist_ok=True)

        if self.hash_file.exists():
            with self.hash_file.open("r") as f:
                self.seen_hashes = set(line.strip() for line in f)

    # -------------------------
    # DUPLICATE CHECK
    # -------------------------
    def compute_hash(self, file_path: Path) -> str:
        hasher = hashlib.sha256()
        with file_path.open("rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def is_duplicate(self, file_path: Path) -> bool:
        img_hash = self.compute_hash(file_path)
        return img_hash in self.seen_hashes

    def register_hash(self, file_path: Path):
        img_hash = self.compute_hash(file_path)
        if img_hash not in self.seen_hashes:
            self.seen_hashes.add(img_hash)
            with self.hash_file.open("a") as f:
                f.write(img_hash + "\n")

    # -------------------------
    # RESOLUTION BUCKET LOGIC
    # -------------------------
    @staticmethod
    def get_resolution_bucket(width: int, height: int) -> Optional[str]:
        min_dim = min(width, height)

        if min_dim >= 2048:
            return "2048"
        elif min_dim >= 1024:
            return "1024"
        elif min_dim >= 512:
            return "512"
        elif min_dim >= 256:
            return "256"

        return None  # reject small images

    # -------------------------
    # SAVE IMAGE TO FINAL STRUCTURE
    # -------------------------
    def save_to_sorted(
        self,
        image_path: Path,
        bucket: str,
        width: int,
        height: int,
    ) -> Optional[Path]:

        resolution_bucket = self.get_resolution_bucket(width, height)

        if resolution_bucket is None:
            return None  # too small

        dest_dir = self.sorted_root / bucket / resolution_bucket
        dest_dir.mkdir(parents=True, exist_ok=True)

        dest_path = dest_dir / image_path.name

        # Avoid overwrite duplicates
        if dest_path.exists():
            return None

        image_path.rename(dest_path)

        self.register_hash(dest_path)

        return dest_path

    # -------------------------
    # REJECT HANDLING
    # -------------------------
    def move_to_rejected(self, file_path: Path, reason: str):
        dest_dir = self.rejected_root / reason
        dest_dir.mkdir(parents=True, exist_ok=True)

        dest_path = dest_dir / file_path.name

        if file_path.exists():
            file_path.rename(dest_path)