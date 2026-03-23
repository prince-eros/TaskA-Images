from __future__ import annotations

import re
from typing import List

from pipeline.models import FilterDecision


INDIAN_POSITIVE_TERMS = {
    "india",
    "indian",
    "bharat",
    "hindu",
    "hinduism",
    "sikh",
    "gurudwara",
    "temple",
    "mandir",
    "mosque",
    "masjid",
    "diwali",
    "holi",
    "durga",
    "ganesh",
    "navratri",
    "onam",
    "pongal",
    "eid",
    "kumbh",
    "rangoli",
    "mehndi",
    "henna",
    "saree",
    "sari",
    "kurta",
    "dhoti",
    "lehenga",
    "ghagra",
    "ghat",
    "thali",
    "chai",
    "masala",
    "jalebi",
    "biryani",
    "taj mahal",
    "rajasthan",
    "kerala",
    "tamil",
    "tamil nadu",
    "karnataka",
    "maharashtra",
    "gujarat",
    "punjab",
    "assam",
    "bengal",
    "kolkata",
    "mumbai",
    "delhi",
    "jaipur",
    "varanasi",
    "hyderabad",
    "chennai",
    "lucknow",
    "goa",
    "himalaya india",
    "ganges",
}

INDIAN_STATE_TERMS = {
    "andhra pradesh",
    "arunachal pradesh",
    "bihar",
    "chhattisgarh",
    "haryana",
    "himachal",
    "jharkhand",
    "madhya pradesh",
    "manipur",
    "meghalaya",
    "mizoram",
    "nagaland",
    "odisha",
    "sikkim",
    "tripura",
    "uttar pradesh",
    "uttarakhand",
    "west bengal",
}

NEGATIVE_TERMS = {
    "europe",
    "american",
    "usa",
    "united states",
    "canada",
    "mexico",
    "brazil",
    "africa",
    "chinese",
    "china",
    "japan",
    "korea",
    "russia",
    "australia",
    "paris",
    "london",
    "new york",
    "tokyo",
    "rome",
    "berlin",
    "mexican",
    "italian",
    "french",
    "german",
    "spanish",
    "western",
}


class IndianContentFilter:
    def __init__(self) -> None:
        self.positive_terms = INDIAN_POSITIVE_TERMS | INDIAN_STATE_TERMS
        self.negative_terms = NEGATIVE_TERMS

    def evaluate(
        self,
        title: str,
        description: str,
        tags: List[str],
        query: str,
        bucket: str,
    ) -> FilterDecision:
        text = " ".join([title or "", description or "", " ".join(tags or []), query or ""]).lower()
        text = re.sub(r"\s+", " ", text).strip()

        positive_hits = self._count_matches(text, self.positive_terms)
        negative_hits = self._count_matches(text, self.negative_terms)

        score = 0.0
        score += min(1.0, positive_hits * 0.17)
        score += 0.25 if ("indian" in text or "india" in text) else 0.0
        score -= min(0.9, negative_hits * 0.25)

        strong_negative = negative_hits >= 2 and positive_hits == 0
        if strong_negative:
            return FilterDecision(False, max(0.0, score), "strong_non_indian_signals")

        threshold = 0.38 if bucket == "people_portraits" else 0.5
        if score < threshold:
            return FilterDecision(False, max(0.0, score), "insufficient_indian_relevance")

        return FilterDecision(True, min(1.0, score), "indian_relevance_ok")

    @staticmethod
    def _count_matches(text: str, terms: set[str]) -> int:
        count = 0
        for term in terms:
            if term in text:
                count += 1
        return count
