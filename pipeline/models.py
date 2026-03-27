from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ImageCandidate:
    source: str
    query: str
    image_url: str
    original_url: str
    page_url: str
    source_id: str
    title: str = ""
    description: str = ""
    tags: List[str] = field(default_factory=list)
    width: int = 0
    height: int = 0
    license: str = ""
    download_location: str = ""
    alternate_urls: Dict[str, str] = field(default_factory=dict)
    extra: Dict[str, str] = field(default_factory=dict)


@dataclass
class ValidationResult:
    accepted: bool
    reason: str
    width: int
    height: int
    blur_variance: float
    watermark_score: float


@dataclass
class FilterDecision:
    accepted: bool
    score: float
    reason: str


@dataclass
class CategorizationDecision:
    bucket: str
    confidence: float
    matched_terms: List[str]


@dataclass
class LogRecord:
    image_id: str
    bucket: str
    source: str
    query: str
    image_url: str
    local_path: str
    resolution: Dict[str, int]
    assigned_tier: str
    license: str
    status: str
    reason: str
    timestamp: str
    original_url: Optional[str] = None
