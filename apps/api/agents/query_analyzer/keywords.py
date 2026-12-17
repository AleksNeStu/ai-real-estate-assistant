"""
The multilingual vocabulary the classifier matches against.

Every keyword list, every extraction pattern and the word-boundary matcher
that keeps a short keyword from matching inside a longer word live here.
The analyzer inherits the lists as class attributes, so
`QueryAnalyzer.CITY_VARIANTS` still answers exactly as it did when the
analyzer was one module.
"""

import re
from typing import Dict

from .base import QueryAnalyzerBase

_WORD_BOUNDARY_CACHE: Dict[str, "re.Pattern[str]"] = {}


def _word_match(keyword: str, text: str) -> bool:
    """Match keyword with word boundaries. Short keywords (≤3 chars) require
    boundaries to prevent false positives like 'or' inside 'mortgage'."""
    if len(keyword) <= 3:
        if keyword not in _WORD_BOUNDARY_CACHE:
            _WORD_BOUNDARY_CACHE[keyword] = re.compile(r"\b" + re.escape(keyword) + r"\b")
        return bool(_WORD_BOUNDARY_CACHE[keyword].search(text))
    return keyword in text


# =========================================================================
# KEYWORDS FOR INTENT CLASSIFICATION (Multilingual: EN, RU, TR)
# =========================================================================

# Property search keywords (merged retrieval + filtered search)
PROPERTY_SEARCH_KEYWORDS = [
    "show",
    "find",
    "list",
    "search",
    "get",
    "display",
    "want",
    "need",
    "looking for",
    "give me",
    "apartments",
    "houses",
    "properties",
    "listings",
    "показать",
    "найти",
    "список",
    "поиск",
    "дать",
    "квартиры",
    "дома",
    "недвижимость",  # RU
    "göster",
    "bul",
    "listele",
    "ara",
    "ver",
    "istiyorum",
    "daireler",
    "evler",
    "emlak",  # TR
]

COMPARISON_KEYWORDS = [
    "compare",
    "versus",
    "vs",
    "difference",
    "between",
    "better",
    "cheaper",
    "more expensive",
    "bigger",
    "smaller",
    "which is",
    "or",
    "сравнить",
    "против",
    "разница",
    "между",
    "лучше",
    "дешевле",
    "или",  # RU
    "karşılaştır",
    "fark",
    "arasında",
    "daha iyi",
    "daha ucuz",
    "mi",
    "mı",  # TR
]

# Strong comparison indicators (require explicit comparison context)
COMPARISON_STRONG_KEYWORDS = [
    "compare",
    "versus",
    "vs",
    "difference between",
    "between x and",
    "or",
    "which is better",
    "сравнить",
    "против",
    "или",
    "karşılaştır",
]

MORTGAGE_KEYWORDS = [
    "calculate",
    "compute",
    "how much",
    "total cost",
    "monthly payment",
    "mortgage",
    "interest",
    "loan",
    "down payment",
    "apr",
    "rate",
    "amortization",
    "рассчитать",
    "посчитать",
    "сколько",
    "ипотека",
    "кредит",
    "процент",
    "взнос",  # RU
    "hesapla",
    "ne kadar",
    "toplam",
    "kredi",
    "ipotek",
    "faiz",
    "peşinat",  # TR
]

MARKET_ANALYSIS_KEYWORDS = [
    "average",
    "mean",
    "median",
    "statistics",
    "trend",
    "distribution",
    "analyze",
    "analysis",
    "insights",
    "market",
    "price per",
    "per sqm",
    "per square",
    "средняя",
    "медиана",
    "статистика",
    "тренд",
    "анализ",
    "рынок",
    "за квадрат",  # RU
    "ortalama",
    "medyan",
    "istatistik",
    "trend",
    "analiz",
    "piyasa",
    "metrekare",  # TR
]

LOCATION_KEYWORDS = [
    "neighborhood",
    "district",
    "area",
    "location",
    "region",
    "zone",
    "near",
    "nearby",
    "around",
    "close to",
    "distance from",
    "commute",
    "transport",
    "amenities",
    "schools",
    "safety",
    "crime",
    "район",
    "районе",
    "локация",
    "рядом",
    "близко",
    "транспорт",
    "школы",
    "безопасность",  # RU
    "mahalle",
    "bölge",
    "konum",
    "yakın",
    "yakınında",
    "ulaşım",
    "okullar",
    "güvenlik",  # TR
]

DOCUMENT_QA_KEYWORDS = [
    "this property",
    "that property",
    "the property",
    "this listing",
    "that one",
    "the one",
    "previous property",
    "last property",
    "last one",
    "above property",
    "mentioned property",
    "tell me more about",
    "more about it",
    "more about that",
    "more about this",
    "tell me about",
    "tell me more",
    "эта квартира",
    "этот дом",
    "та квартира",
    "предыдущ",
    "последн",
    "упомянут",
    "подробнее",  # RU
    "bu daire",
    "bu ev",
    "o daire",
    "önceki",
    "son",
    "bahsedilen",
    "daha fazla",  # TR
]

# Weak document QA indicators (need context to be meaningful)
DOCUMENT_QA_WEAK_KEYWORDS = [
    "it",
    "this",
    "that",
]

RECOMMENDATION_KEYWORDS = [
    "recommend",
    "suggest",
    "best",
    "optimal",
    "top",
    "ideal",
    "perfect",
    "most suitable",
    "good",
    "great",
    "value for money",
    "порекомендуй",
    "лучший",
    "топ",
    "идеальный",
    "хороший",
    "выгодный",  # RU
    "öner",
    "tavsiye",
    "en iyi",
    "ideal",
    "mükemmel",
    "iyi",  # TR
]

# Urgency keywords
URGENCY_KEYWORDS = [
    "asap",
    "urgent",
    "immediately",
    "right now",
    "quickly",
    "soon",
    "fast",
    "срочно",
    "немедленно",
    "быстро",
    "скоро",  # RU
    "acil",
    "hemen",
    "çabuk",
    "yakında",  # TR
]

# Visualization keywords
VISUALIZATION_KEYWORDS = [
    "chart",
    "graph",
    "plot",
    "visualize",
    "trend",
    "over time",
    "comparison table",
    "график",
    "диаграмм",
    "таблиц",
    "сравнен",  # RU
    "grafik",
    "tablo",
    "çizelge",  # TR
]

# Filter extraction patterns
# Price: match currency symbols or explicitly "price"/"cost" context if just number
# For now, keeping simple but avoiding 4-digit years in specific ranges if possible?
# Actually, let's keep the pattern but filter results later.
PRICE_PATTERN = re.compile(r"\$?\d{1,5}(?:,\d{3})*(?:\.\d{2})?")
ROOMS_PATTERN = re.compile(
    r"(?<!\d)(\d{1,2})[- ](?:bed(?:room)?|room|pok(?:oj|ój)|комнат|odalı)", re.IGNORECASE
)
CITY_PATTERN = re.compile(
    r"\b(warsaw|krakow|gdansk|wroclaw|poznan|warszawa|kraków|gdańsk|wrocław|poznań|варшав|краков|гданьск|вроцлав|познан|varşova)\w*",
    re.IGNORECASE,
)
# Added 'построен' (built) and 'yapı' (building/built) stems
YEAR_PATTERN = re.compile(r"(?:built|year|год|yıl|построен|yapı)[\D]{0,10}(\d{4})", re.IGNORECASE)
# Allow suffixes on class/rating words (e.g. sınıf-ı, класс-а)
ENERGY_PATTERN = re.compile(
    r"(?:energy|epc|энергия|enerji)(?:\s+(?:class|rating|класс|sınıf)\w*)?\s+([A-G])\b",
    re.IGNORECASE,
)

# City normalization map
CITY_VARIANTS = {
    "Warsaw": ["warsaw", "warszawa", "варшав", "varşova"],
    "Krakow": ["krakow", "kraków", "краков"],
    "Gdansk": ["gdansk", "gdańsk", "гданьск"],
    "Wroclaw": ["wroclaw", "wrocław", "вроцлав"],
    "Poznan": ["poznan", "poznań", "познан"],
}

# Multilingual Amenities - using stems for better matching
PARKING_KEYWORDS = {
    "parking",
    "garage",
    "парковк",
    "гараж",
    "otopark",
    "garaj",
}  # парковк(а/и/ой)
GARDEN_KEYWORDS = {"garden", "yard", "сад", "двор", "bahçe"}
POOL_KEYWORDS = {"pool", "бассейн", "havuz"}
FURNISHED_KEYWORDS = {"furnished", "мебель", "меблир", "eşyalı", "mobilyalı"}  # меблир(ованная)
ELEVATOR_KEYWORDS = {"elevator", "lift", "лифт", "asansör", "winda"}


class QueryKeywordMixin(QueryAnalyzerBase):
    """
    The keyword vocabulary, as class attributes of the analyzer.

    The analyzer reads them through `self`, and code outside the package
    reads them through the analyzer class, so the lists stay where they
    were: on `QueryAnalyzer`.
    """

    PROPERTY_SEARCH_KEYWORDS = PROPERTY_SEARCH_KEYWORDS
    COMPARISON_KEYWORDS = COMPARISON_KEYWORDS
    COMPARISON_STRONG_KEYWORDS = COMPARISON_STRONG_KEYWORDS
    MORTGAGE_KEYWORDS = MORTGAGE_KEYWORDS
    MARKET_ANALYSIS_KEYWORDS = MARKET_ANALYSIS_KEYWORDS
    LOCATION_KEYWORDS = LOCATION_KEYWORDS
    DOCUMENT_QA_KEYWORDS = DOCUMENT_QA_KEYWORDS
    DOCUMENT_QA_WEAK_KEYWORDS = DOCUMENT_QA_WEAK_KEYWORDS
    RECOMMENDATION_KEYWORDS = RECOMMENDATION_KEYWORDS
    URGENCY_KEYWORDS = URGENCY_KEYWORDS
    VISUALIZATION_KEYWORDS = VISUALIZATION_KEYWORDS
    PRICE_PATTERN = PRICE_PATTERN
    ROOMS_PATTERN = ROOMS_PATTERN
    CITY_PATTERN = CITY_PATTERN
    YEAR_PATTERN = YEAR_PATTERN
    ENERGY_PATTERN = ENERGY_PATTERN
    CITY_VARIANTS = CITY_VARIANTS
    PARKING_KEYWORDS = PARKING_KEYWORDS
    GARDEN_KEYWORDS = GARDEN_KEYWORDS
    POOL_KEYWORDS = POOL_KEYWORDS
    FURNISHED_KEYWORDS = FURNISHED_KEYWORDS
    ELEVATOR_KEYWORDS = ELEVATOR_KEYWORDS
