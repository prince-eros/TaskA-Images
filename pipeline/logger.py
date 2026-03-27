from __future__ import annotations

import csv
import json
import logging
from datetime import datetime
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import DefaultDict, Dict, List

from pipeline.models import LogRecord


class JsonLogger:
    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.records: List[Dict] = []

        if self.log_path.exists():
            with self.log_path.open("r", encoding="utf-8-sig") as file_obj:
                raw_text = file_obj.read()
            self.records = self._load_records_safely(raw_text)

    def append(self, record: LogRecord) -> None:
        self.records.append(asdict(record))
        self.save_all()

    def save_all(self) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("w", encoding="utf-8") as file_obj:
            json.dump(self.records, file_obj, indent=2)

    def _load_records_safely(self, raw_text: str) -> List[Dict]:
        try:
            loaded = json.loads(raw_text)
            return loaded if isinstance(loaded, list) else []
        except json.JSONDecodeError:
            recovered = self._recover_prefix_records(raw_text)
            self._backup_corrupt_log(raw_text)
            self.records = recovered
            self.save_all()
            return recovered

    @staticmethod
    def _recover_prefix_records(raw_text: str) -> List[Dict]:
        text = raw_text.lstrip("\ufeff").strip()
        if not text:
            return []

        decoder = json.JSONDecoder()
        idx = 0
        recovered: List[Dict] = []

        if text.startswith("["):
            idx = 1

        while idx < len(text):
            while idx < len(text) and text[idx] in " \r\n\t,":
                idx += 1

            if idx >= len(text) or text[idx] == "]":
                break

            try:
                obj, next_idx = decoder.raw_decode(text, idx)
            except json.JSONDecodeError:
                break

            if isinstance(obj, dict):
                recovered.append(obj)

            idx = next_idx

        return recovered

    def _backup_corrupt_log(self, raw_text: str) -> None:
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        backup_path = self.log_path.with_name(
            f"{self.log_path.stem}.corrupt_{timestamp}.json"
        )
        backup_path.write_text(raw_text, encoding="utf-8")


class StatsLogger:
    def __init__(self, csv_path: Path) -> None:
        self.csv_path = csv_path
        self.stats: DefaultDict[str, DefaultDict[str, DefaultDict[str, int]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(int))
        )
        self._load_existing_csv()

    def rebuild_from_records(self, records: List[Dict]) -> None:
        self.stats = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))

        for record in records:
            if record.get("status") != "accepted":
                continue

            bucket = str(record.get("bucket", "") or "")
            source = str(record.get("source", "") or "")
            tier = str(record.get("assigned_tier", "") or "")

            if not bucket or not source:
                continue
            if tier not in {"256", "512", "1024", "2048"}:
                continue

            self.stats[bucket][source][tier] += 1
            self.stats[bucket][source]["total"] += 1

        self._flush()

    def increment(self, bucket: str, source: str, tier: str) -> None:
        self.stats[bucket][source][tier] += 1
        self.stats[bucket][source]["total"] += 1
        self._flush()

    def _flush(self) -> None:
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)

        with self.csv_path.open("w", newline="", encoding="utf-8") as file_obj:
            writer = csv.writer(file_obj)

            writer.writerow([
                "bucket",
                "source",
                "count_256",
                "count_512",
                "count_1024",
                "count_2048",
                "total",
            ])

            for bucket in sorted(self.stats.keys()):
                for source in sorted(self.stats[bucket].keys()):
                    data = self.stats[bucket][source]

                    writer.writerow([
                        bucket,
                        source,
                        data.get("256", 0),
                        data.get("512", 0),
                        data.get("1024", 0),
                        data.get("2048", 0),
                        data.get("total", 0),
                    ])

    def _load_existing_csv(self) -> None:
        if not self.csv_path.exists():
            return

        with self.csv_path.open("r", newline="", encoding="utf-8-sig") as file_obj:
            reader = csv.DictReader(file_obj)

            for row in reader:
                bucket = (row.get("bucket") or "").strip()
                source = (row.get("source") or "").strip()

                if not bucket or not source:
                    continue

                for tier in ["256", "512", "1024", "2048", "total"]:
                    key = f"count_{tier}" if tier != "total" else "total"
                    value = row.get(key, "0")

                    try:
                        self.stats[bucket][source][tier] = int(value)
                    except (TypeError, ValueError):
                        self.stats[bucket][source][tier] = 0


# =========================================================
# STANDARD LOGGER (FOR CONSOLE LOGGING)
# =========================================================

def _setup_console_logger():
    logger = logging.getLogger("pipeline")
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


# ✅ GLOBAL LOGGER (USED IN PIPELINE)
LOGGER = _setup_console_logger()