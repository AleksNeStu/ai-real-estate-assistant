"""
Multi-language support for AI Real Estate Assistant.

Supported languages:
- English (en)
- Polish (pl)
- Spanish (es)
- German (de)
- French (fr)
- Italian (it)
- Portuguese (pt)
- Russian (ru)
- Chinese (zh)
"""

from typing import Any, Dict

from .de import DE
from .en import EN
from .es import ES
from .fr import FR
from .helpers import (
    _normalize_translations,
    get_available_languages,
    get_language_name,
    get_text,
)
from .it import IT
from .languages import LANGUAGES
from .pl import PL
from .pt import PT
from .ru import RU
from .zh import ZH

# Translation dictionaries
TRANSLATIONS: Dict[str, Dict[str, Any]] = {
    "en": EN,
    "pl": PL,
    "es": ES,
    "de": DE,
    "fr": FR,
    "it": IT,
    "pt": PT,
    "ru": RU,
    "zh": ZH,
}

_normalize_translations(TRANSLATIONS, base_lang="en")

__all__ = [
    "LANGUAGES",
    "TRANSLATIONS",
    "get_text",
    "get_language_name",
    "get_available_languages",
    "_normalize_translations",
]
