from __future__ import annotations

import argparse
from pathlib import Path

from pipeline.pipeline import IndianCulturalPipeline
from pipeline.logger import LOGGER
from pipeline.config import PipelineConfig
from pipeline.storage_manager import StorageManager
from pipeline.metadata_writer import MetadataWriter
from pipeline.progress_tracker import ProgressTracker
from pipeline.source_manager import SourceManager

pipeline.source_manager = SourceManager(
    api_keys=api_keys,
    project_root=project_root,
    timeout_seconds=config.timeout_seconds,
    max_retries=config.max_retries,
)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Indian Cultural Image Scraper"
    )

    # -------------------------
    # MODES
    # -------------------------
    parser.add_argument(
        "--bucket",
        type=str,
        help="Run for a single bucket (e.g., people_portraits)",
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Run for all buckets",
    )

    # -------------------------
    # COUNTS
    # -------------------------
    parser.add_argument(
        "--count",
        type=int,
        help="Total images for a single bucket",
    )

    parser.add_argument(
        "--count-per-bucket",
        type=int,
        help="Images per bucket when using --all",
    )

    # -------------------------
    # OPTIONAL FILTERS
    # -------------------------
    parser.add_argument(
        "--source",
        type=str,
        help="Run only a specific source (pexels, pixabay, etc.)",
    )

    parser.add_argument(
        "--tier",
        type=str,
        choices=["256", "512", "1024", "2048"],
        help="Only collect images for a specific resolution tier",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    # -------------------------
    # VALIDATION
    # -------------------------
    if not args.bucket and not args.all:
        raise ValueError("You must specify either --bucket or --all")

    if args.bucket and args.all:
        raise ValueError("Use either --bucket or --all, not both")

    if args.bucket and not args.count:
        raise ValueError("--count is required when using --bucket")

    if args.all and not args.count_per_bucket:
        raise ValueError("--count-per-bucket is required when using --all")

    # -------------------------
    # INIT CORE COMPONENTS
    # -------------------------
    project_root = Path(__file__).resolve().parent

    config = PipelineConfig(project_root=project_root)

    # Inject tier filter if provided
    if args.tier:
        config.tier_filter = args.tier

    storage = StorageManager(project_root)
    metadata_writer = MetadataWriter()
    progress_tracker = ProgressTracker()

    pipeline = IndianCulturalPipeline()
    pipeline.config = config
    pipeline.storage = storage
    pipeline.metadata_writer = metadata_writer
    pipeline.progress_tracker = progress_tracker

    # -------------------------
    # RUN PIPELINE
    # -------------------------
    if args.bucket:
        pipeline.run(
            bucket=args.bucket,
            count=args.count,
            source=args.source,
        )
    else:
        pipeline.run(
            bucket=None,
            count_per_bucket=args.count_per_bucket,
            source=args.source,
        )


if __name__ == "__main__":
    main()