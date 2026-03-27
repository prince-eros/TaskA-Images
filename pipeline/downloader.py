from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from typing import Tuple, List
from concurrent.futures import ThreadPoolExecutor, as_completed

from utils.request_handler import RequestHandler


class Downloader:
    def __init__(self, timeout_seconds: int = 30, max_retries: int = 3, workers: int = 6):
        self.request_handler = RequestHandler(timeout_seconds=timeout_seconds, max_retries=max_retries)
        self.workers = workers

    # -------------------------
    # SINGLE DOWNLOAD
    # -------------------------
    def download_image(self, image_url: str, destination: Path) -> Tuple[Path, str]:
        destination.parent.mkdir(parents=True, exist_ok=True)

        with self.request_handler.get(image_url, stream=True) as response:
            response.raise_for_status()

            content_type = response.headers.get("Content-Type", "")
            extension = self._infer_extension(image_url, content_type)

            final_path = destination.with_suffix(extension)

            digest = hashlib.sha256()

            with final_path.open("wb") as f:
                for chunk in response.iter_content(chunk_size=1024 * 64):
                    if chunk:
                        f.write(chunk)
                        digest.update(chunk)

        return final_path, digest.hexdigest()

    # -------------------------
    # MULTI DOWNLOAD (CONCURRENT)
    # -------------------------
    def download_batch(self, items: List[Tuple[str, Path]]) -> List[Tuple[Path, str]]:
        results = []

        with ThreadPoolExecutor(max_workers=self.workers) as executor:
            futures = [
                executor.submit(self.download_image, url, path)
                for url, path in items
            ]

            for future in as_completed(futures):
                try:
                    results.append(future.result())
                except Exception as e:
                    print(f"[ERROR] Download failed: {e}")

        return results

    # -------------------------
    @staticmethod
    def _infer_extension(image_url: str, content_type: str) -> str:
        if content_type:
            guessed = mimetypes.guess_extension(content_type.split(";")[0].strip())
            if guessed:
                return ".jpg" if guessed == ".jpeg" else guessed

        lower = image_url.lower()
        for ext in [".jpg", ".jpeg", ".png", ".webp"]:
            if ext in lower:
                return ".jpg" if ext == ".jpeg" else ext

        return ".jpg"