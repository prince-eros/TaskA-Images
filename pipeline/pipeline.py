from __future__ import annotations

import logging
import re
import shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set

from dotenv import load_dotenv

from pipeline.categorizer import Categorizer
from pipeline.config import PipelineConfig
from pipeline.cursor_tracker import CursorTracker
from pipeline.downloader import Downloader
from pipeline.indian_content_filter import IndianContentFilter
from pipeline.logger import JsonLogger, StatsLogger
from pipeline.metadata_writer import MetadataWriter
from pipeline.models import ImageCandidate, LogRecord
from pipeline.progress_tracker import ProgressTracker
from pipeline.resolution_sorter import assign_tier
from pipeline.source_manager import SourceManager
from pipeline.storage_manager import StorageManager
from pipeline.validator import Validator


LOGGER = logging.getLogger(__name__)


class IndianCulturalPipeline:
    def __init__(self, config: PipelineConfig, api_keys: Dict[str, str]) -> None:
        self.config = config
        self.api_keys = api_keys

        self.source_manager = SourceManager(api_keys=api_keys, timeout_seconds=config.timeout_seconds)
        self.downloader = Downloader(timeout_seconds=config.timeout_seconds, max_retries=config.max_retries)
        self.validator = Validator(
            watermark_threshold=config.watermark_threshold,
            min_blur_variance=config.min_blur_variance,
            max_dimension=config.max_dimension,
            blur_tolerance=config.blur_tolerance,
        )
        self.indian_filter = IndianContentFilter()
        self.categorizer = Categorizer()
        self.storage = StorageManager(
            project_root=config.project_root,
            bucket_labels=config.bucket_labels,
            accepted_extension=config.accepted_extension,
        )
        self.metadata_writer = MetadataWriter()
        self.json_logger = JsonLogger(config.project_root / "download_log.json")
        self.stats_logger = StatsLogger(config.project_root / "collection_stats.csv")
        self.stats_logger.rebuild_from_records(self.json_logger.records)
        self.progress_tracker = ProgressTracker(config.project_root / "progress.json")
        self.cursor_tracker = CursorTracker(config.project_root / "processed" / "page_cursors.json")

        self.seen_urls: Set[str] = set()
        self.seen_hashes: Set[str] = set()

    @staticmethod
    def from_env(project_root: Path) -> "IndianCulturalPipeline":
        load_dotenv(project_root / ".env")

        import os

        api_keys = {
            "pexels": os.getenv("PEXELS_API_KEY", "").strip(),
            "pixabay": os.getenv("PIXABAY_API_KEY", "").strip(),
            "unsplash": os.getenv("UNSPLASH_API_KEY", "").strip(),
            "europeana": os.getenv("EUROPEANA_API_KEY", "").strip(),
            "nypl": os.getenv("NYPL_API_KEY", "").strip(),
        }
        return IndianCulturalPipeline(config=PipelineConfig(project_root=project_root), api_keys=api_keys)

    def validate_api_keys(self) -> List[str]:
        missing = []
        for source in self.config.source_priority:
            key = self.api_keys.get(source, "")
            if not key:
                missing.append(source)
        return missing

    def run(self, bucket: Optional[str] = None, source: Optional[str] = None, audit_existing: bool = False) -> None:
        missing = self.validate_api_keys()
        if missing:
            raise RuntimeError(
                "Missing API keys. Populate .env before running any collection calls. "
                f"Missing: {', '.join(missing)}"
            )

        if bucket and bucket not in self.config.buckets:
            raise ValueError(f"Unsupported bucket '{bucket}'.")
        if source and source not in self.config.source_priority:
            raise ValueError(f"Unsupported source '{source}'.")

        self.storage.initialize()
        self._bootstrap_resume_state()

        if audit_existing:
            moved_count = self.audit_sorted_dataset(bucket=bucket)
            LOGGER.info("Audit completed. Moved %s mismatched images to rejected.", moved_count)

        selected_buckets = [bucket] if bucket else self.config.buckets
        for selected_bucket in selected_buckets:
            self._collect_bucket(selected_bucket, source_filter=source)

    def audit_sorted_dataset(self, bucket: Optional[str] = None) -> int:
        bucket_labels_reverse = {label: key for key, label in self.config.bucket_labels.items()}
        selected_buckets = {bucket} if bucket else set(self.config.buckets)

        accepted_record_index: Dict[str, int] = {}
        for idx, record in enumerate(self.json_logger.records):
            if record.get("status") != "accepted":
                continue
            key = str(record.get("local_path", "") or "").replace("/", "\\").lower()
            if key:
                accepted_record_index[key] = idx

        moved = 0
        for image_path in self.storage.sorted_root.rglob("*.jpg"):
            if len(image_path.parts) < 3:
                continue

            bucket_label = image_path.parts[-3]
            bucket_name = bucket_labels_reverse.get(bucket_label)
            if not bucket_name or bucket_name not in selected_buckets:
                continue

            txt_path = image_path.with_suffix(".txt")
            text_content = txt_path.read_text(encoding="utf-8", errors="ignore") if txt_path.exists() else ""

            source = self._extract_meta_value(text_content, "Source") or "unknown"
            original_url = self._extract_meta_value(text_content, "Original URL") or ""

            validation = self.validator.validate(image_path)
            if not validation.accepted:
                reason = f"audit_{validation.reason}"
                new_path = self._move_sorted_to_rejected(image_path, txt_path, bucket_name, source, reason)
                self._mark_record_rejected(image_path, new_path, reason)
                moved += 1
                continue

            filter_decision = self.indian_filter.evaluate(
                title=text_content,
                description=original_url,
                tags=[],
                query=bucket_name.replace("_", " "),
                bucket=bucket_name,
            )
            if not filter_decision.accepted:
                reason = "audit_non_indian_content"
                new_path = self._move_sorted_to_rejected(image_path, txt_path, bucket_name, source, reason)
                self._mark_record_rejected(image_path, new_path, reason)
                moved += 1
                continue

            categorization = self.categorizer.categorize(
                title=text_content,
                description=original_url,
                tags=[],
                fallback_bucket=bucket_name,
            )
            if (
                categorization.bucket != bucket_name
                and categorization.confidence >= 0.8
                and not self._text_has_bucket_signal(text_content + " " + original_url, bucket_name)
            ):
                reason = "audit_incorrect_category"
                new_path = self._move_sorted_to_rejected(image_path, txt_path, bucket_name, source, reason)
                self._mark_record_rejected(image_path, new_path, reason)
                moved += 1

        if moved:
            self.json_logger.save_all()
        self.rebuild_tracking_from_sorted(bucket=bucket)

        return moved

    def rebuild_tracking_from_sorted(self, bucket: Optional[str] = None) -> None:
        bucket_labels_reverse = {label: key for key, label in self.config.bucket_labels.items()}
        selected_buckets = {bucket} if bucket else set(self.config.buckets)

        rebuilt = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))

        for image_path in self.storage.sorted_root.rglob("*.jpg"):
            if len(image_path.parts) < 3:
                continue

            bucket_label = image_path.parts[-3]
            tier = image_path.parts[-2]
            bucket_name = bucket_labels_reverse.get(bucket_label)
            if not bucket_name or bucket_name not in selected_buckets:
                continue
            if tier not in {"256", "512", "1024", "2048"}:
                continue

            txt_path = image_path.with_suffix(".txt")
            source = "unknown"
            if txt_path.exists():
                text_content = txt_path.read_text(encoding="utf-8", errors="ignore")
                extracted = self._extract_meta_value(text_content, "Source")
                if extracted:
                    source = extracted.lower().strip()

            if source not in self.config.source_priority:
                continue

            rebuilt[bucket_name][source][tier] += 1
            rebuilt[bucket_name][source]["total"] += 1

        self.progress_tracker.progress = {
            bucket_name: {
                source: int(source_data.get("total", 0))
                for source, source_data in source_map.items()
            }
            for bucket_name, source_map in rebuilt.items()
        }
        self.progress_tracker.flush()

        self.stats_logger.stats = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        for bucket_name, source_map in rebuilt.items():
            for source, source_data in source_map.items():
                for tier in ["256", "512", "1024", "2048", "total"]:
                    self.stats_logger.stats[bucket_name][source][tier] = int(source_data.get(tier, 0))
        self.stats_logger._flush()

    def _collect_bucket(self, bucket: str, source_filter: Optional[str] = None) -> None:
        LOGGER.info("Collecting bucket: %s", bucket)
        queries = self.config.bucket_queries[bucket]
        bucket_target_total = sum(self.config.source_distribution.values())
        existing_count = self._count_existing_bucket_images(bucket)
        tier_counts = self._count_bucket_tiers(bucket)
        target_per_tier = bucket_target_total // 4 if bucket_target_total > 0 else 0
        sparse_needed = self._sparse_tier_extra_needed(tier_counts)

        if existing_count >= bucket_target_total and sparse_needed == 0:
            LOGGER.info("[%s] total already complete -> %s/%s", bucket, existing_count, bucket_target_total)
            return
        if existing_count >= bucket_target_total and sparse_needed > 0:
            LOGGER.info(
                "[%s] base total reached (%s/%s) but sparse tiers need top-up (%s)",
                bucket,
                existing_count,
                bucket_target_total,
                sparse_needed,
            )

        tracked_total = self.progress_tracker.bucket_total(bucket)
        if tracked_total < existing_count:
            LOGGER.info("[%s] progress sync -> existing files %s, tracked %s", bucket, existing_count, tracked_total)

        total_accepted = max(existing_count, tracked_total)
        selected_sources = [source_filter] if source_filter else self.config.source_priority

        for source in selected_sources:
            target_count = self.config.source_distribution[source]
            accepted_count = min(target_count, self.progress_tracker.get_source_count(bucket, source))
            processed_count = 0
            extra_needed = self._sparse_tier_extra_needed(tier_counts)
            source_hard_cap = target_count + extra_needed
            bucket_hard_cap = bucket_target_total + self.config.extra_collection_cap_per_bucket
            if accepted_count >= source_hard_cap:
                LOGGER.info("[%s] %s -> %s/%s", bucket, source.capitalize(), accepted_count, target_count)
                continue

            page_by_query = {
                query: self.cursor_tracker.get_page(bucket=bucket, source=source, query=query)
                for query in queries
            }

            while accepted_count < source_hard_cap and total_accepted < bucket_hard_cap:
                progressed = False
                for query in queries:
                    page = page_by_query[query]
                    if page > self.config.max_pages_per_query:
                        continue

                    try:
                        candidates = self.source_manager.search(
                            source=source,
                            query=query,
                            page=page,
                            per_page=min(self.config.per_request_page_size, 80),
                        )
                    except Exception as exc:
                        LOGGER.warning("Search failed for source=%s query=%s page=%s: %s", source, query, page, exc)
                        page_by_query[query] += 1
                        self.cursor_tracker.set_page(bucket=bucket, source=source, query=query, page=page_by_query[query])
                        continue

                    page_by_query[query] += 1
                    self.cursor_tracker.set_page(bucket=bucket, source=source, query=query, page=page_by_query[query])
                    if not candidates:
                        continue

                    progressed = True
                    for candidate in candidates:
                        if accepted_count >= source_hard_cap or total_accepted >= bucket_hard_cap:
                            break
                        preferred_tier = self._preferred_tier(tier_counts, target_per_tier)
                        processed_count += 1
                        LOGGER.info(
                            "[%s] %s processing candidate #%s | accepted %s/%s | preferred_tier %s",
                            bucket,
                            source.capitalize(),
                            processed_count,
                            accepted_count,
                            target_count,
                            preferred_tier,
                        )
                        accepted, accepted_tier = self._process_candidate(
                            candidate=candidate,
                            target_bucket=bucket,
                            preferred_tier=preferred_tier,
                        )
                        if accepted:
                            accepted_count = self.progress_tracker.increment_source(bucket, source, amount=1)
                            total_accepted += 1
                            if accepted_tier:
                                tier_counts[accepted_tier] = tier_counts.get(accepted_tier, 0) + 1
                            LOGGER.info(
                                "[%s] %s accepted image #%s -> %s/%s | Total %s/%s",
                                bucket,
                                source.capitalize(),
                                accepted_count,
                                accepted_count,
                                target_count,
                                total_accepted,
                                bucket_target_total,
                            )

                if not progressed:
                    LOGGER.warning(
                        "No more results for bucket=%s source=%s before target reached (%s/%s)",
                        bucket,
                        source,
                        accepted_count,
                        target_count,
                    )
                    break

            self._log_progress(bucket, source, accepted_count, target_count, total_accepted, bucket_target_total)

            if total_accepted >= bucket_hard_cap:
                LOGGER.info("[%s] Total -> %s/%s", bucket, total_accepted, bucket_target_total)
                break

    def _process_candidate(self, candidate: ImageCandidate, target_bucket: str, preferred_tier: str) -> tuple[bool, str]:
        selected_url = self._select_image_url_for_tier(candidate, preferred_tier)
        if not selected_url:
            self._log_rejected(candidate, target_bucket, reason="missing_image_url")
            return False, ""

        if selected_url in self.seen_urls:
            self._log_rejected(candidate, target_bucket, reason="duplicate_url")
            return False, ""

        candidate.image_url = selected_url

        # Metadata-first screening reduces wasteful downloads and later rejection churn.
        filter_decision = self.indian_filter.evaluate(
            title=candidate.title,
            description=candidate.description,
            tags=candidate.tags,
            query=candidate.query,
            bucket=target_bucket,
        )
        if not filter_decision.accepted:
            self._log_rejected(
                candidate,
                target_bucket,
                reason=f"metadata_{filter_decision.reason}",
                details={"indian_score": f"{filter_decision.score:.3f}"},
            )
            return False, ""

        pre_categorization = self.categorizer.categorize(
            title=candidate.title,
            description=candidate.description,
            tags=candidate.tags,
            fallback_bucket=target_bucket,
        )
        if (
            pre_categorization.bucket != target_bucket
            and pre_categorization.confidence >= 0.7
            and not self._has_target_bucket_signal(candidate, target_bucket)
        ):
            self._log_rejected(
                candidate,
                target_bucket,
                reason="metadata_incorrect_category",
                details={
                    "predicted_bucket": pre_categorization.bucket,
                    "confidence": f"{pre_categorization.confidence:.3f}",
                },
            )
            return False, ""

        raw_base = self.storage.raw_download_path(
            source=candidate.source,
            bucket=target_bucket,
            source_id=f"{candidate.source_id}_{len(self.seen_urls)}",
        )

        if self._raw_file_exists(raw_base):
            self._log_rejected(candidate, target_bucket, reason="duplicate_file_existing")
            return False, ""

        try:
            raw_path, digest = self.downloader.download(candidate.image_url, raw_base)
        except Exception as exc:
            self._log_rejected(candidate, target_bucket, reason=f"download_failed:{exc}")
            return False, ""

        if digest in self.seen_hashes:
            rejected_path = self.storage.save_rejected(
                raw_path=raw_path,
                reason="duplicate_hash",
                source=candidate.source,
                bucket=target_bucket,
                source_id=candidate.source_id,
            )
            self._log_rejected(candidate, target_bucket, reason="duplicate_hash", local_path=str(rejected_path))
            return False, ""

        validation = self.validator.validate(raw_path)
        if not validation.accepted:
            rejected_path = self.storage.save_rejected(
                raw_path=raw_path,
                reason=validation.reason,
                source=candidate.source,
                bucket=target_bucket,
                source_id=candidate.source_id,
            )
            self._log_rejected(
                candidate,
                target_bucket,
                reason=validation.reason,
                local_path=str(rejected_path),
                width=validation.width,
                height=validation.height,
                details={
                    "blur_variance": f"{validation.blur_variance:.3f}",
                    "watermark_score": f"{validation.watermark_score:.3f}",
                    "max_dimension": str(self.config.max_dimension),
                },
            )
            return False, ""

        filter_decision = self.indian_filter.evaluate(
            title=candidate.title,
            description=candidate.description,
            tags=candidate.tags,
            query=candidate.query,
            bucket=target_bucket,
        )
        if not filter_decision.accepted:
            rejected_path = self.storage.save_rejected(
                raw_path=raw_path,
                reason=filter_decision.reason,
                source=candidate.source,
                bucket=target_bucket,
                source_id=candidate.source_id,
            )
            self._log_rejected(
                candidate,
                target_bucket,
                reason=filter_decision.reason,
                local_path=str(rejected_path),
                width=validation.width,
                height=validation.height,
                details={"indian_score": f"{filter_decision.score:.3f}"},
            )
            return False, ""

        categorization = self.categorizer.categorize(
            title=candidate.title,
            description=candidate.description,
            tags=candidate.tags,
            fallback_bucket=target_bucket,
        )
        if (
            categorization.bucket != target_bucket
            and categorization.confidence >= 0.6
            and not self._has_target_bucket_signal(candidate, target_bucket)
        ):
            rejected_path = self.storage.save_rejected(
                raw_path=raw_path,
                reason="incorrect_category",
                source=candidate.source,
                bucket=target_bucket,
                source_id=candidate.source_id,
            )
            self._log_rejected(
                candidate,
                target_bucket,
                reason="incorrect_category",
                local_path=str(rejected_path),
                width=validation.width,
                height=validation.height,
                details={
                    "predicted_bucket": categorization.bucket,
                    "confidence": f"{categorization.confidence:.3f}",
                },
            )
            return False, ""

        tier = assign_tier(validation.width, validation.height)
        image_stem = self.storage.reserve_image_stem(target_bucket)
        final_path = self.storage.save_accepted(
            raw_path=raw_path,
            bucket=target_bucket,
            tier=tier,
            image_stem=image_stem,
        )

        license_name = candidate.license or self.config.source_license_defaults.get(candidate.source, "unknown")
        self.metadata_writer.write_description(
            image_path=final_path,
            bucket=target_bucket,
            source=candidate.source,
            license_name=license_name,
            original_url=candidate.original_url or candidate.page_url,
            title=candidate.title,
            tags=candidate.tags,
        )

        self.seen_urls.add(candidate.image_url)
        self.seen_hashes.add(digest)
        self.stats_logger.increment(bucket=target_bucket, source=candidate.source, tier=tier)

        log_record = LogRecord(
            image_id=image_stem,
            bucket=target_bucket,
            source=candidate.source,
            query=candidate.query,
            image_url=candidate.image_url,
            local_path=str(final_path),
            resolution={"width": validation.width, "height": validation.height},
            assigned_tier=tier,
            license=license_name,
            status="accepted",
            reason="accepted",
            timestamp=datetime.utcnow().isoformat(timespec="seconds") + "Z",
            original_url=candidate.original_url,
        )
        self.json_logger.append(log_record)
        return True, tier

    def _log_rejected(
        self,
        candidate: ImageCandidate,
        target_bucket: str,
        reason: str,
        local_path: str = "",
        width: int = 0,
        height: int = 0,
        details: Optional[Dict[str, str]] = None,
    ) -> None:
        txt_path = self._write_rejection_txt(
            candidate=candidate,
            target_bucket=target_bucket,
            reason=reason,
            local_path=local_path,
            width=width,
            height=height,
            details=details,
        )
        if candidate.image_url:
            self.seen_urls.add(candidate.image_url)
        log_record = LogRecord(
            image_id=f"rejected_{candidate.source}_{candidate.source_id}",
            bucket=target_bucket,
            source=candidate.source,
            query=candidate.query,
            image_url=candidate.image_url,
            local_path=local_path or str(txt_path),
            resolution={"width": width, "height": height},
            assigned_tier="",
            license=candidate.license or self.config.source_license_defaults.get(candidate.source, "unknown"),
            status="rejected",
            reason=reason,
            timestamp=datetime.utcnow().isoformat(timespec="seconds") + "Z",
            original_url=candidate.original_url,
        )
        self.json_logger.append(log_record)

    def _write_rejection_txt(
        self,
        candidate: ImageCandidate,
        target_bucket: str,
        reason: str,
        local_path: str,
        width: int,
        height: int,
        details: Optional[Dict[str, str]],
    ) -> Path:
        if local_path:
            txt_path = Path(local_path).with_suffix(".txt")
        else:
            safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", candidate.source_id or "unknown")[:80]
            safe_reason = re.sub(r"[^a-zA-Z0-9_-]", "_", reason)[:40]
            txt_path = (
                self.config.project_root
                / "rejected"
                / f"{candidate.source}_{target_bucket}_{safe_id}_{safe_reason}.txt"
            )

        license_name = candidate.license or self.config.source_license_defaults.get(candidate.source, "unknown")
        return self.metadata_writer.write_rejection_description(
            txt_path=txt_path,
            bucket=target_bucket,
            source=candidate.source,
            license_name=license_name,
            original_url=candidate.original_url or candidate.page_url,
            query=candidate.query,
            reason=reason,
            width=width,
            height=height,
            details=details,
        )

    def _bootstrap_resume_state(self) -> None:
        accepted_counts = defaultdict(lambda: defaultdict(int))

        for record in self.json_logger.records:
            image_url = str(record.get("image_url", "") or "").strip()
            if image_url:
                self.seen_urls.add(image_url)

            if record.get("status") != "accepted":
                continue

            bucket = str(record.get("bucket", "") or "")
            source = str(record.get("source", "") or "")
            if bucket not in self.config.buckets or source not in self.config.source_priority:
                continue
            accepted_counts[bucket][source] += 1

        for bucket, source_map in accepted_counts.items():
            for source, count_from_log in source_map.items():
                tracked = self.progress_tracker.get_source_count(bucket, source)
                if count_from_log > tracked:
                    self.progress_tracker.set_source_count(bucket, source, count_from_log)

    def _count_existing_bucket_images(self, bucket: str) -> int:
        bucket_path = self.storage.sorted_root / self.config.bucket_labels[bucket]
        if not bucket_path.exists():
            return 0
        return sum(1 for _ in bucket_path.rglob("*.jpg"))

    @staticmethod
    def _raw_file_exists(raw_base: Path) -> bool:
        parent = raw_base.parent
        if not parent.exists():
            return False
        pattern = f"{raw_base.name}.*"
        return any(parent.glob(pattern))

    def _has_target_bucket_signal(self, candidate: ImageCandidate, target_bucket: str) -> bool:
        terms = self.categorizer.bucket_terms.get(target_bucket, [])
        if not terms:
            return False

        text = " ".join(
            [
                candidate.title or "",
                candidate.description or "",
                " ".join(candidate.tags or []),
                candidate.query or "",
            ]
        ).lower()
        return any(term in text for term in terms)

    def _text_has_bucket_signal(self, text: str, target_bucket: str) -> bool:
        terms = self.categorizer.bucket_terms.get(target_bucket, [])
        lowered = text.lower()
        return any(term in lowered for term in terms)

    @staticmethod
    def _extract_meta_value(text: str, key: str) -> str:
        pattern = rf"\[{re.escape(key)}:\s*(.*?)\]"
        match = re.search(pattern, text)
        return (match.group(1).strip() if match else "")

    def _move_sorted_to_rejected(
        self,
        image_path: Path,
        txt_path: Path,
        bucket: str,
        source: str,
        reason: str,
    ) -> Path:
        if not image_path.exists():
            return self.storage.rejected_root / "missing_image.jpg"

        stem = image_path.stem
        safe_reason = re.sub(r"[^a-zA-Z0-9_-]", "_", reason)[:60] or "audit_rejected"
        safe_source = re.sub(r"[^a-zA-Z0-9_-]", "_", source)[:30] or "unknown"
        safe_bucket = re.sub(r"[^a-zA-Z0-9_-]", "_", bucket)[:40] or "bucket"
        base_name = f"{safe_source}_{safe_bucket}_{stem}_{safe_reason}"
        destination = self.storage.rejected_root / f"{base_name}.jpg"
        suffix = 1
        while destination.exists():
            destination = self.storage.rejected_root / f"{base_name}_{suffix}.jpg"
            suffix += 1

        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(image_path), str(destination))

        if txt_path.exists():
            shutil.move(str(txt_path), str(destination.with_suffix(".txt")))

        return destination

    def _mark_record_rejected(self, old_image_path: Path, new_image_path: Path, reason: str) -> None:
        old_key = str(old_image_path).replace("/", "\\").lower()
        for record in self.json_logger.records:
            record_key = str(record.get("local_path", "") or "").replace("/", "\\").lower()
            if record.get("status") == "accepted" and record_key == old_key:
                record["status"] = "rejected"
                record["reason"] = reason
                record["local_path"] = str(new_image_path)
                break

    def _rebuild_progress_from_logs(self) -> None:
        rebuilt = defaultdict(lambda: defaultdict(int))
        for record in self.json_logger.records:
            if record.get("status") != "accepted":
                continue
            bucket = str(record.get("bucket", "") or "")
            source = str(record.get("source", "") or "")
            if bucket and source:
                rebuilt[bucket][source] += 1

        self.progress_tracker.progress = {
            bucket: {source: int(count) for source, count in source_map.items()}
            for bucket, source_map in rebuilt.items()
        }
        self.progress_tracker.flush()

    @staticmethod
    def _log_progress(
        bucket: str,
        source: str,
        source_count: int,
        source_target: int,
        total_count: int,
        total_target: int,
    ) -> None:
        LOGGER.info("[%s] %s -> %s/%s", bucket, source.capitalize(), source_count, source_target)
        LOGGER.info("[%s] Total -> %s/%s", bucket, total_count, total_target)

    def _count_bucket_tiers(self, bucket: str) -> Dict[str, int]:
        bucket_dir = self.storage.sorted_root / self.config.bucket_labels[bucket]
        counts = {"256": 0, "512": 0, "1024": 0, "2048": 0}
        for tier in ["256", "512", "1024", "2048"]:
            tier_dir = bucket_dir / tier
            if tier_dir.exists():
                counts[tier] = sum(1 for _ in tier_dir.glob("*.jpg"))
        return counts

    @staticmethod
    def _preferred_tier(tier_counts: Dict[str, int], target_per_tier: int) -> str:
        deficits = {
            tier: max(0, target_per_tier - int(tier_counts.get(tier, 0)))
            for tier in ["256", "512", "1024", "2048"]
        }
        return max(deficits, key=deficits.get)

    def _sparse_tier_extra_needed(self, tier_counts: Dict[str, int]) -> int:
        needed = 0
        for tier, minimum in self.config.sparse_tier_minimums.items():
            needed += max(0, int(minimum) - int(tier_counts.get(tier, 0)))
        return needed

    @staticmethod
    def _select_image_url_for_tier(candidate: ImageCandidate, preferred_tier: str) -> str:
        alt = candidate.alternate_urls or {}
        tier_order = {
            "256": ["small", "tiny", "preview", "webformat", "medium", "regular", "image_url"],
            "512": ["medium", "webformat", "large", "regular", "image_url"],
            "1024": ["large", "large2x", "fullhd", "full", "image_url"],
            "2048": ["original", "raw", "large2x", "fullhd", "large", "full", "image_url"],
        }
        for key in tier_order.get(preferred_tier, ["image_url"]):
            if key == "image_url" and candidate.image_url:
                return candidate.image_url
            value = alt.get(key, "")
            if value:
                return value
        return candidate.image_url
