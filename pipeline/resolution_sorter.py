from __future__ import annotations


def assign_tier(width: int, height: int) -> str:
    shorter = min(width, height)
    # Heuristic buckets to keep sparse edge tiers populated in long-running collection.
    if shorter < 640:
        return "256"
    if shorter < 1280:
        return "512"
    if shorter < 1792:
        return "1024"
    return "2048"


def is_image_large_format(width: int, height: int, min_short_side: int = 2048) -> bool:
    """Check if image meets large format requirements (>2048px minimum on shorter side)."""
    if width <= 0 or height <= 0:
        return False
    shorter = min(width, height)
    return shorter >= min_short_side


def get_pixel_count(width: int, height: int) -> int:
    """Get total pixel count of image."""
    return max(0, width * height)

