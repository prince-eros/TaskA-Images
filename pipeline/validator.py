from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from pipeline.models import ValidationResult


class Validator:
    def __init__(
        self,
        watermark_threshold: float,
        min_blur_variance: float,
        max_dimension: int,
        blur_tolerance: float,
    ) -> None:
        self.watermark_threshold = watermark_threshold
        self.min_blur_variance = min_blur_variance
        self.max_dimension = max_dimension
        self.blur_tolerance = max(0.0, blur_tolerance)

    def validate(self, image_path: Path) -> ValidationResult:
        try:
            with Image.open(image_path) as image:
                image = image.convert("RGB")
                width, height = image.size
                array = np.asarray(image, dtype=np.float32)
        except Exception as exc:
            return ValidationResult(
                accepted=False,
                reason=f"unreadable_image:{exc}",
                width=0,
                height=0,
                blur_variance=0.0,
                watermark_score=0.0,
            )

        blur_variance = self._blur_variance(array)
        watermark_score = self._watermark_score(array)

        if width < 256 or height < 256:
            return ValidationResult(False, "too_small", width, height, blur_variance, watermark_score)
        if width > self.max_dimension or height > self.max_dimension:
            return ValidationResult(
                False,
                f"pixel_limit_exceeded:max_{self.max_dimension}",
                width,
                height,
                blur_variance,
                watermark_score,
            )
        if watermark_score > self.watermark_threshold and blur_variance < self.min_blur_variance:
            return ValidationResult(
                False,
                "watermark_detected_and_blurry",
                width,
                height,
                blur_variance,
                watermark_score,
            )
        if watermark_score > self.watermark_threshold:
            return ValidationResult(False, "watermark_detected", width, height, blur_variance, watermark_score)
        relaxed_blur_min = self.min_blur_variance - self.blur_tolerance
        if blur_variance < self.min_blur_variance:
            if blur_variance >= relaxed_blur_min:
                return ValidationResult(True, "ok_blur_tolerated", width, height, blur_variance, watermark_score)
            return ValidationResult(False, "blurry", width, height, blur_variance, watermark_score)

        return ValidationResult(True, "ok", width, height, blur_variance, watermark_score)

    @staticmethod
    def _blur_variance(rgb: np.ndarray) -> float:
        gray = rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114
        dx = np.diff(gray, axis=1)
        dy = np.diff(gray, axis=0)
        grad = np.concatenate([dx.ravel(), dy.ravel()])
        return float(np.var(grad))

    @staticmethod
    def _watermark_score(rgb: np.ndarray) -> float:
        gray = rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114
        h, w = gray.shape
        region_h = max(int(h * 0.15), 1)
        region_w = max(int(w * 0.15), 1)

        corners = [
            gray[:region_h, :region_w],
            gray[:region_h, -region_w:],
            gray[-region_h:, :region_w],
            gray[-region_h:, -region_w:],
        ]

        scores = []
        for corner in corners:
            if corner.size == 0:
                continue
            bright_ratio = float(np.mean(corner > 235))
            dark_ratio = float(np.mean(corner < 20))
            extreme_ratio = bright_ratio + dark_ratio

            # Text-like overlays are often high-contrast, low-variance corner patches.
            local_std = float(np.std(corner))
            edge_density = float(np.mean(np.abs(np.diff(corner, axis=0))) + np.mean(np.abs(np.diff(corner, axis=1))))

            extreme_score = min(1.0, extreme_ratio * 2.2)
            edge_score = min(1.0, edge_density / 22.0)
            flatness_score = min(1.0, max(0.0, (70.0 - local_std) / 70.0))

            # Conservative blend: require simultaneous evidence, not just one noisy cue.
            score = extreme_score * edge_score * flatness_score
            scores.append(score)

        if not scores:
            return 0.0
        return float(max(scores))
