from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from typing import Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class Downloader:
    def __init__(self, timeout_seconds: int = 30, max_retries: int = 3) -> None:
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()
        retry = Retry(
            total=max_retries,
            read=max_retries,
            connect=max_retries,
            backoff_factor=1.0,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=frozenset(["GET"]),
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def download(self, image_url: str, destination: Path) -> Tuple[Path, str]:
        destination.parent.mkdir(parents=True, exist_ok=True)

        with self.session.get(image_url, stream=True, timeout=self.timeout_seconds) as response:
            response.raise_for_status()
            content_type = response.headers.get("Content-Type", "")
            extension = self._infer_extension(image_url=image_url, content_type=content_type)
            final_path = destination.with_suffix(extension)

            digest = hashlib.sha256()
            with final_path.open("wb") as out_file:
                for chunk in response.iter_content(chunk_size=1024 * 64):
                    if not chunk:
                        continue
                    out_file.write(chunk)
                    digest.update(chunk)

        return final_path, digest.hexdigest()

    @staticmethod
    def _infer_extension(image_url: str, content_type: str) -> str:
        if content_type:
            guessed = mimetypes.guess_extension(content_type.split(";")[0].strip())
            if guessed in {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}:
                return ".jpg" if guessed == ".jpeg" else guessed

        lower_url = image_url.lower()
        for ext in [".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"]:
            if ext in lower_url:
                return ".jpg" if ext == ".jpeg" else ext
        return ".jpg"
