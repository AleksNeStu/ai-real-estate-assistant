"""The helpers that read the translation catalogues."""

from typing import Any, Dict


def _normalize_translations(translations: Dict[str, Dict[str, Any]], base_lang: str = "en") -> None:
    base = translations.get(base_lang, {})
    base_keys = set(base.keys())
    for lang, strings in translations.items():
        if lang == base_lang:
            continue
        for key in base_keys:
            if key not in strings:
                strings[key] = base[key]
            elif not isinstance(strings.get(key), str) and isinstance(base.get(key), str):
                strings[key] = base[key]


def get_text(key: str, lang: str = "en") -> str:
    """
    Get translated text for a key.

    Args:
        key: Translation key
        lang: Language code (default: en)

    Returns:
        Translated text, or key if not found
    """
    from . import TRANSLATIONS

    if lang not in TRANSLATIONS:
        lang = "en"

    value = TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(key)
    if isinstance(value, str):
        return value
    fallback = TRANSLATIONS["en"].get(key)
    if isinstance(fallback, str):
        return fallback
    return key


def get_language_name(lang_code: str) -> str:
    """Get display name for language code."""
    from . import LANGUAGES

    return LANGUAGES.get(lang_code, lang_code)


def get_available_languages() -> Dict[str, str]:
    """Get dictionary of available languages."""
    from . import LANGUAGES

    return LANGUAGES.copy()
