from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Dict, List


class MetadataWriter:
    def write_description(
        self,
        image_path: Path,
        bucket: str,
        source: str,
        license_name: str,
        original_url: str,
        title: str,
        tags: List[str],
    ) -> Path:
        txt_path = image_path.with_suffix(".txt")
        description = self._compose_description(bucket=bucket, title=title, tags=tags)

        content = (
            f"{description}\n"
            f"[Source: {source}]\n"
            f"[License: {license_name}]\n"
            f"[Original URL: {original_url}]\n"
            f"[Download date: {date.today().isoformat()}]\n"
        )

        txt_path.write_text(content, encoding="utf-8")
        return txt_path

    @staticmethod
    def _compose_description(bucket: str, title: str, tags: List[str]) -> str:
        safe_title = (title or "Indian cultural scene").strip()
        selected_tags = ", ".join(tags[:4]) if tags else "Indian heritage"

        sentence_1 = (
            f"This image captures an Indian cultural context within the {bucket.replace('_', ' ')} category, "
            f"featuring {safe_title.lower()}."
        )
        sentence_2 = (
            "Visual cues such as attire, environment, and regional motifs suggest a strong connection "
            "to real-world Indian traditions and lived experiences."
        )
        sentence_3 = f"Key metadata indicators include: {selected_tags}."

        return f"{sentence_1} {sentence_2} {sentence_3}"

    def write_rejection_description(
        self,
        txt_path: Path,
        bucket: str,
        source: str,
        license_name: str,
        original_url: str,
        query: str,
        reason: str,
        width: int,
        height: int,
        details: Dict[str, str] | None = None,
    ) -> Path:
        detail_lines = []
        for key, value in (details or {}).items():
            detail_lines.append(f"[{key}: {value}]")

        text = (
            f"This image was rejected for the {bucket.replace('_', ' ')} bucket after pipeline validation. "
            f"The rejection reason was '{reason}', based on Indian-culture relevance and image-quality checks. "
            f"Pixel evaluation produced resolution {width}x{height}, and threshold rules were applied before final exclusion.\n"
            f"[Status: rejected]\n"
            f"[Reason: {reason}]\n"
            f"[Source: {source}]\n"
            f"[License: {license_name}]\n"
            f"[Original URL: {original_url}]\n"
            f"[Query: {query}]\n"
            f"[Resolution: {width}x{height}]\n"
            f"[Download date: {date.today().isoformat()}]\n"
        )
        if detail_lines:
            text += "\n" + "\n".join(detail_lines) + "\n"

        txt_path.parent.mkdir(parents=True, exist_ok=True)
        txt_path.write_text(text, encoding="utf-8")
        return txt_path
