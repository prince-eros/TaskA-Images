from __future__ import annotations

import time
from collections import defaultdict
from typing import Dict


class ProgressTracker:
    def __init__(self):
        self.progress = defaultdict(lambda: defaultdict(int))
        self.start_time = time.time()
        self.last_log_time = 0

    # -------------------------
    # UPDATE COUNT
    # -------------------------
    def increment_source(self, bucket: str, source: str, amount: int = 1) -> int:
        self.progress[bucket][source] += amount
        return self.progress[bucket][source]

    def get_source_count(self, bucket: str, source: str) -> int:
        return self.progress[bucket][source]

    def get_bucket_total(self, bucket: str) -> int:
        return sum(self.progress[bucket].values())

    # -------------------------
    # ETA CALCULATION
    # -------------------------
    def _compute_eta(self, current: int, target: int) -> str:
        elapsed = time.time() - self.start_time

        if current == 0:
            return "ETA: calculating..."

        rate = current / elapsed  # images per second
        remaining = target - current

        if rate <= 0:
            return "ETA: unknown"

        eta_seconds = remaining / rate

        mins = int(eta_seconds // 60)
        secs = int(eta_seconds % 60)

        return f"{mins}m {secs}s"

    # -------------------------
    # LOG PROGRESS (SMART)
    # -------------------------
    def log_progress(
        self,
        bucket: str,
        source: str,
        current: int,
        target: int,
    ):
        now = time.time()

        # Avoid spamming logs (print every ~2 sec)
        if now - self.last_log_time < 2:
            return

        self.last_log_time = now

        elapsed = now - self.start_time
        rate = current / elapsed if elapsed > 0 else 0

        eta = self._compute_eta(current, target)

        print(
            f"[PROGRESS] Bucket={bucket} | Source={source} | "
            f"{current}/{target} images | "
            f"Speed={rate:.2f} img/s | {eta}"
        )

    # -------------------------
    # FINAL SUMMARY
    # -------------------------
    def print_summary(self):
        total_time = time.time() - self.start_time

        print("\n===== FINAL SUMMARY =====")
        for bucket, sources in self.progress.items():
            total = sum(sources.values())
            print(f"{bucket}: {total} images")

        print(f"Total time: {total_time:.2f} sec")