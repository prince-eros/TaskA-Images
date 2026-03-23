from __future__ import annotations

import argparse
import logging
from pathlib import Path

from pipeline.config import BUCKETS, SOURCE_PRIORITY
from pipeline.pipeline import IndianCulturalPipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Indian cultural image pipeline runner")
    parser.add_argument(
        "--bucket",
        choices=BUCKETS,
        help="Run only one bucket, for example: people_portraits",
    )
    parser.add_argument(
        "--source",
        choices=SOURCE_PRIORITY,
        help="Optional source filter, for example: pexels",
    )
    parser.add_argument(
        "--audit-existing",
        action="store_true",
        help="Audit existing files in indian_cultural_sorted and move mismatches to rejected before collection.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    project_root = Path(__file__).resolve().parent
    pipeline = IndianCulturalPipeline.from_env(project_root=project_root)

    missing = pipeline.validate_api_keys()
    if missing:
        logging.error("Missing API keys in .env. Fill values before making API calls: %s", ", ".join(missing))
        return

    pipeline.run(bucket=args.bucket, source=args.source, audit_existing=args.audit_existing)
    logging.info("Pipeline completed.")


if __name__ == "__main__":
    main()
