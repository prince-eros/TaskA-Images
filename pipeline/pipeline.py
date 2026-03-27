from __future__ import annotations

import time
from typing import Optional, List

from pipeline.logger import LOGGER


class IndianCulturalPipeline:
    def run(
        self,
        bucket: Optional[str] = None,
        count: Optional[int] = None,
        count_per_bucket: Optional[int] = None,
        source: Optional[str] = None,
    ) -> None:

        # -------------------------
        # DETERMINE TARGETS
        # -------------------------
        if bucket:
            buckets = [bucket]
            target_per_bucket = count or self.config.target_images_per_bucket
        else:
            buckets = self.config.buckets
            target_per_bucket = count_per_bucket or self.config.target_images_per_bucket

        LOGGER.info(f"[START] Buckets={buckets} Target={target_per_bucket}")

        self.storage.initialize()
        self.bootstrap_resume_state()

        for b in buckets:
            self._collect_bucket(b, target_per_bucket, source_filter=source)

        self.progress_tracker.print_summary()

    # =========================================================
    # CORE COLLECTION LOOP (SCALABLE)
    # =========================================================
    def _collect_bucket(
        self,
        bucket: str,
        target_total: int,
        source_filter: Optional[str] = None,
    ):

        LOGGER.info(f"[COLLECTING] Bucket={bucket} Target={target_total}")

        queries = self.config.bucket_queries[bucket]

        total_accepted = self.progress_tracker.get_bucket_total(bucket)

        selected_sources = (
            [source_filter]
            if source_filter
            else self.source_manager.active_source_names()
        )

        start_time = time.time()

        # =========================================================
        # LOOP UNTIL TARGET OR EXHAUSTION
        # =========================================================
        while total_accepted < target_total:

            progress_made = False

            for source in selected_sources:

                if total_accepted >= target_total:
                    break

                accepted_count = self.progress_tracker.get_source_count(bucket, source)

                for query in queries:

                    page = self.cursor_tracker.get_page(bucket, source, query)

                    try:
                        candidates = self.source_manager.search(
                            source=source,
                            query=query,
                            page=page,
                            per_page=self.config.per_request_page_size,
                        )
                    except Exception as e:
                        LOGGER.warning(f"[ERROR] {source} query={query}: {e}")
                        continue

                    # Move cursor forward
                    self.cursor_tracker.set_page(bucket, source, query, page + 1)

                    if not candidates:
                        continue

                    progress_made = True

                    # -------------------------
                    # DOWNLOAD (CONCURRENT BATCH)
                    # -------------------------
                    batch = [
                        (c.image_url, self._build_raw_path(bucket, source, c))
                        for c in candidates
                    ]

                    downloaded = self.downloader.download_batch(batch)

                    for (img_path, _), candidate in zip(downloaded, candidates):

                        if total_accepted >= target_total:
                            break

                        # -------------------------
                        # DUPLICATE CHECK
                        # -------------------------
                        if self.storage.is_duplicate(img_path):
                            self.storage.move_to_rejected(img_path, "duplicate")
                            continue

                        # -------------------------
                        # VALIDATION
                        # -------------------------
                        validation = self.validator.validate(img_path)

                        if not validation.is_valid:
                            self.storage.move_to_rejected(img_path, validation.reason)
                            continue

                        # -------------------------
                        # SAVE TO FINAL STRUCTURE
                        # -------------------------
                        saved_path = self.storage.save_to_sorted(
                            img_path,
                            bucket,
                            validation.width,
                            validation.height,
                        )

                        if not saved_path:
                            continue

                        # -------------------------
                        # METADATA
                        # -------------------------
                        self.metadata_writer.write(candidate, saved_path)

                        # -------------------------
                        # UPDATE STATE
                        # -------------------------
                        self.progress_tracker.increment_source(bucket, source, 1)
                        total_accepted += 1

                        # -------------------------
                        # LIVE PROGRESS
                        # -------------------------
                        self.progress_tracker.log_progress(
                            bucket=bucket,
                            source=source,
                            current=total_accepted,
                            target=target_total,
                        )

            # =========================================================
            # STOP IF NO MORE DATA
            # =========================================================
            if not progress_made:
                LOGGER.warning(
                    f"[STOP] No more results available for bucket={bucket}"
                )
                break

        LOGGER.info(
            f"[DONE] Bucket={bucket} collected={total_accepted}/{target_total}"
        )

    # =========================================================
    # RAW PATH BUILDER
    # =========================================================
    def _build_raw_path(self, bucket: str, source: str, candidate) -> str:
        filename = candidate.image_url.split("/")[-1].split("?")[0]
        return self.storage.raw_root / source / bucket / filename

    # =========================================================
    # RESUME STATE
    # =========================================================
    def bootstrap_resume_state(self):
        LOGGER.info("[RESUME] Loading previous progress state")

        # Already handled via:
        # - cursor_tracker
        # - storage hash system
        # - progress_tracker

        pass