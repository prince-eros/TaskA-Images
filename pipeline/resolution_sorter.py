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
