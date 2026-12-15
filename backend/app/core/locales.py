SUPPORTED_LOCALES: tuple[str, ...] = (
    "en",
    "hi",
    "es",
    "fr",
    "de",
    "pt",
    "ar",
    "zh-CN",
    "zh-TW",
    "ja",
    "ko",
    "it",
    "nl",
    "ru",
    "tr",
    "id",
    "vi",
    "th",
    "bn",
    "ur",
    "mr",
    "ta",
    "te",
    "gu",
    "pa",
    "pl",
    "sv",
    "da",
    "nb",
    "uk",
)
RTL_LOCALES = frozenset({"ar", "ur"})
DEFAULT_LOCALE = "en"


def safe_locale(value: str | None) -> str:
    return value if value in SUPPORTED_LOCALES else DEFAULT_LOCALE
