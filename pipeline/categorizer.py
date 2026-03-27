from __future__ import annotations

from typing import Dict, List, Tuple

from pipeline.config import BUCKETS
from pipeline.models import CategorizationDecision


BUCKET_TERMS: Dict[str, List[str]] = {
    "people_portraits": [
        "portrait",
        "face",
        "elderly",
        "wrinkles",
        "young boy",
        "young girl",
        "man",
        "woman",
        "people",
        "person",
        "close up",
        "expression",
        "headshot",
        "tribal",
        "sadhu",
    ],
    "clothing_textiles": [
        "saree",
        "sari",
        "silk",
        "banarasi",
        "phulkari",
        "embroidery",
        "fabric",
        "textile",
        "weaving",
        "handloom",
        "loom",
        "dupatta",
        "lehenga",
        "choli",
        "block print",
        "attire",
        "outfit",
        "weave",
        "brocade",
        "kanchipuram",
    ],
    "architecture": [
        "temple",
        "fort",
        "palace",
        "monument",
        "mosque",
        "gopuram",
        "dome",
        "stepwell",
        "baoli",
        "heritage",
        "facade",
        "arch",
    ],
    "landscape_nature": [
        "mountain",
        "river",
        "forest",
        "beach",
        "desert",
        "backwaters",
        "himalaya",
        "thar",
        "ghats",
        "nature",
        "valley",
        "waterfall",
    ],
    "urban_street": [
        "street",
        "market",
        "bazaar",
        "traffic",
        "shop",
        "city",
        "rickshaw",
        "vendor",
        "metro",
        "junction",
        "road",
    ],
    "rural_village": [
        "village",
        "rural",
        "farmer",
        "farming",
        "paddy",
        "field",
        "mud house",
        "countryside",
        "bullock",
        "agriculture",
        "hamlet",
    ],
    "food_drink": [
        "thali",
        "biryani",
        "street food",
        "chai",
        "sweets",
        "dosa",
        "chaat",
        "cuisine",
        "dish",
        "meal",
        "snack",
        "spice",
    ],
    "festivals_rituals": [
        "holi",
        "diwali",
        "wedding",
        "puja",
        "ritual",
        "festival",
        "ganesh",
        "durga",
        "celebration",
        "procession",
        "bharatanatyam",
        "dance",
    ],
    "objects_artifacts": [
        "handicraft",
        "pottery",
        "instrument",
        "brass",
        "artifact",
        "sculpture",
        "idol",
        "sitar",
        "craft",
        "object",
        "carving",
    ],
    "animals_wildlife": [
        "tiger",
        "elephant",
        "peacock",
        "cow",
        "monkey",
        "wildlife",
        "animal",
        "bird",
        "jungle",
        "safari",
    ],
    "art_design": [
        "painting",
        "mural",
        "rangoli",
        "madhubani",
        "warli",
        "art",
        "design",
        "illustration",
        "folk art",
        "miniature",
        "canvas",
    ],
    "abstract_texture": [
        "pattern",
        "texture",
        "lattice",
        "kolam",
        "block print",
        "motif",
        "abstract",
        "ornament",
        "surface",
        "tile",
        "geometry",
    ],
}


class Categorizer:
    def __init__(self) -> None:
        self.bucket_terms = BUCKET_TERMS

    def categorize(self, title: str, description: str, tags: List[str], fallback_bucket: str) -> CategorizationDecision:
        text = " ".join([title or "", description or "", " ".join(tags or [])]).lower()
        bucket_scores: Dict[str, Tuple[int, List[str]]] = {}

        for bucket in BUCKETS:
            terms = self.bucket_terms.get(bucket, [])
            matched = [term for term in terms if term in text]
            bucket_scores[bucket] = (len(matched), matched)

        best_bucket = fallback_bucket
        best_score = bucket_scores.get(fallback_bucket, (0, []))[0]

        for bucket, (score, _) in bucket_scores.items():
            if score > best_score:
                best_bucket = bucket
                best_score = score

        matched_terms = bucket_scores.get(best_bucket, (0, []))[1]
        confidence = min(1.0, 0.2 + (best_score * 0.2))

        return CategorizationDecision(bucket=best_bucket, confidence=confidence, matched_terms=matched_terms)
