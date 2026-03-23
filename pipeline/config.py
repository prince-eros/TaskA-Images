from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List


BUCKETS: List[str] = [
    "people_portraits",
    "clothing_textiles",
    "architecture",
    "landscape_nature",
    "urban_street",
    "rural_village",
    "food_drink",
    "festivals_rituals",
    "objects_artifacts",
    "animals_wildlife",
    "art_design",
    "abstract_texture",
]

BUCKET_LABELS: Dict[str, str] = {
    "people_portraits": "01_people_portraits",
    "clothing_textiles": "02_clothing_textiles",
    "architecture": "03_architecture",
    "landscape_nature": "04_landscape_nature",
    "urban_street": "05_urban_street",
    "rural_village": "06_rural_village",
    "food_drink": "07_food_drink",
    "festivals_rituals": "08_festivals_rituals",
    "objects_artifacts": "09_objects_artifacts",
    "animals_wildlife": "10_animals_wildlife",
    "art_design": "11_art_design",
    "abstract_texture": "12_abstract_texture",
}

SOURCE_PRIORITY: List[str] = [
    "pexels",
    "pixabay",
    "unsplash",
    "nypl",
    "europeana",
]

SOURCE_DISTRIBUTION: Dict[str, int] = {
    "pexels": 170,
    "pixabay": 140,
    "unsplash": 110,
    "nypl": 0,
    "europeana": 0,
}

SOURCE_LICENSE_DEFAULTS: Dict[str, str] = {
    "pexels": "free-commercial",
    "pixabay": "free-commercial",
    "unsplash": "unsplash-license",
    "nypl": "rights-statement",
    "europeana": "cc-or-rights-statement",
}

BUCKET_QUERIES: Dict[str, List[str]] = {
    "people_portraits": [
        "Indian woman portrait",
        "Indian elderly man face",
        "Rajasthani people",
        "Indian traditional dress portrait",
        "Indian village woman portrait",
        "Indian man turban portrait",
    ],
    "clothing_textiles": [
        "Indian saree silk",
        "Banarasi fabric",
        "phulkari embroidery",
        "Indian weaving handloom",
        "Indian textile jewelry",
        "Kanchipuram silk saree",
    ],
    "architecture": [
        "Hindu temple architecture",
        "Rajasthan fort",
        "Mughal monument",
        "Indian palace architecture",
        "Indian mosque monument",
        "South Indian temple gopuram",
    ],
    "landscape_nature": [
        "Kerala backwaters",
        "Himalaya landscape",
        "Thar desert",
        "Indian mountains rivers forests",
        "Kerala backwaters",
        "Indian beaches landscape",
        "Indian forests nature",
    ],
    "urban_street": [
        "Mumbai street market",
        "Delhi bazaar",
        "Indian rickshaw",
        "Indian city streets",
        "Indian traffic market shops",
        "Indian urban street life",
    ],
    "rural_village": [
        "Indian village life",
        "paddy field farmer",
        "rural India",
        "Indian farming village",
        "Indian mud houses village",
        "Indian rural agriculture",
    ],
    "food_drink": [
        "Indian thali food",
        "masala dosa",
        "Indian street food chaat",
        "Indian biryani",
        "Indian chai",
        "Indian sweets",
    ],
    "festivals_rituals": [
        "Holi festival colors",
        "Indian wedding ceremony",
        "Durga Puja",
        "Diwali celebration India",
        "Indian puja ritual",
        "Indian dance performance",
    ],
    "objects_artifacts": [
        "Indian brass handicraft",
        "sitar instrument",
        "Indian pottery",
        "Indian artifacts",
        "Indian musical instruments",
        "Indian brass object",
    ],
    "animals_wildlife": [
        "Bengal tiger",
        "Indian elephant",
        "peacock India",
        "Indian monkeys",
        "Indian cows",
        "Indian wildlife",
    ],
    "art_design": [
        "Madhubani painting",
        "Warli art",
        "Indian rangoli design",
        "Indian paintings murals",
        "Madhubani painting",
        "Indian wall mural art",
        "Indian folk art",
    ],
    "abstract_texture": [
        "Indian textile pattern",
        "jali stone lattice",
        "kolam design",
        "Indian block print texture",
        "Indian motif texture",
        "Indian abstract texture",
    ],
}


@dataclass
class PipelineConfig:
    project_root: Path
    timeout_seconds: int = 30
    max_retries: int = 3
    per_request_page_size: int = 80
    max_pages_per_query: int = 20
    watermark_threshold: float = 0.72
    min_blur_variance: float = 50.0
    blur_tolerance: float = 5.0
    max_dimension: int = 2048
    min_short_side: int = 512
    accepted_extension: str = ".jpg"
    sparse_tier_minimums: Dict[str, int] = field(default_factory=lambda: {"256": 20, "2048": 20})
    extra_collection_cap_per_bucket: int = 120
    buckets: List[str] = field(default_factory=lambda: BUCKETS.copy())
    bucket_labels: Dict[str, str] = field(default_factory=lambda: BUCKET_LABELS.copy())
    source_priority: List[str] = field(default_factory=lambda: SOURCE_PRIORITY.copy())
    source_distribution: Dict[str, int] = field(default_factory=lambda: SOURCE_DISTRIBUTION.copy())
    bucket_queries: Dict[str, List[str]] = field(default_factory=lambda: BUCKET_QUERIES.copy())
    source_license_defaults: Dict[str, str] = field(default_factory=lambda: SOURCE_LICENSE_DEFAULTS.copy())
