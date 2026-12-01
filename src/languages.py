"""Language of a gallery: a two-letter code for the lists, and the flag shown next to it.

The language comes from the gallery tags ("language:english", see src.tags):
    E-Hentai / ExHentai   "language:english", "language:translated"; a gallery without any
                          language tag is Japanese (the site does not tag the default language)
    nhentai               "language:english", "language:translated"
    hitomi                "language:english" (from the "language" field of the gallery data)

"translated", "rewrite" and "text cleaned" only say how the text was made, not which
language it is, so they are skipped. "speechless" has no flag.

The list lines keep the code (e.g. "EN") after the site name, and the windows show the flag
instead: assets/flags/<code>.png (made from the MIT-licensed flag-icons set by
tools/make_flags.py). A user can put their own <code>.png in <data folder>/flags/.
"""

from __future__ import annotations

from src import tags as tag_utils

# language name (as the sites write it) -> code used in the lists
CODES = {
    "japanese": "JA", "english": "EN", "chinese": "ZH", "korean": "KO", "spanish": "ES",
    "french": "FR", "german": "DE", "italian": "IT", "russian": "RU", "portuguese": "PT",
    "thai": "TH", "vietnamese": "VI", "indonesian": "ID", "polish": "PL", "dutch": "NL",
    "turkish": "TR", "ukrainian": "UK", "arabic": "AR", "hungarian": "HU", "czech": "CS",
    "greek": "EL", "hebrew": "HE", "tagalog": "TL", "filipino": "TL", "finnish": "FI",
    "swedish": "SV", "norwegian": "NO", "danish": "DA", "romanian": "RO", "slovak": "SK",
    "bulgarian": "BG", "croatian": "HR", "serbian": "SR", "persian": "FA", "malay": "MS",
    "catalan": "CA", "estonian": "ET", "lithuanian": "LT", "latvian": "LV", "slovenian": "SL",
    "mongolian": "MN", "hindi": "HI", "bengali": "BN", "khmer": "KM", "burmese": "MY",
}

# code -> flag (flag-icons name): the country most galleries in that language come from
FLAGS = {
    "JA": "jp", "EN": "gb-eng", "ZH": "cn", "KO": "kr", "ES": "es", "FR": "fr", "DE": "de",
    "IT": "it", "RU": "ru", "PT": "br", "TH": "th", "VI": "vn", "ID": "id", "PL": "pl",
    "NL": "nl", "TR": "tr", "UK": "ua", "AR": "arab", "HU": "hu", "CS": "cz", "EL": "gr",
    "HE": "il", "TL": "ph", "FI": "fi", "SV": "se", "NO": "no", "DA": "dk", "RO": "ro",
    "SK": "sk", "BG": "bg", "HR": "hr", "SR": "rs", "FA": "ir", "MS": "my", "CA": "es-ct",
    "ET": "ee", "LT": "lt", "LV": "lv", "SL": "si", "MN": "mn", "HI": "in", "BN": "bd",
    "KM": "kh", "MY": "mm",
}

NAMES = {}
for _name, _code in CODES.items():
    NAMES.setdefault(_code, _name.capitalize())

NOT_A_LANGUAGE = {"translated", "rewrite", "text cleaned", "speechless"}


def is_code(text: str) -> bool:
    """True for a language code of the lists ("EN", "JA"...)."""
    return text in NAMES


def code_of(name: str) -> str:
    """ "English" -> "EN" ('' when unknown)."""
    return CODES.get(" ".join((name or "").lower().split()), "")


def from_tags(gallery_tags: list[str] | None, site: str = "") -> str:
    """Language code of a gallery from its tags ('' when unknown).

    site is EHENTAI / EXHENTAI / NHENTAI / HITOMI: an E-Hentai / ExHentai gallery with tags but
    no language tag is Japanese.
    """
    if not gallery_tags:
        return ""
    for tag in gallery_tags:
        namespace, name = tag_utils.split(tag)
        if namespace in ("language", "l", "lang") and name not in NOT_A_LANGUAGE:
            code = code_of(name)
            if code:
                return code
    has_language_tag = any(tag_utils.split(tag)[0] in ("language", "l", "lang") for tag in gallery_tags)
    if site in ("EHENTAI", "EXHENTAI") and not has_language_tag:
        return "JA"
    return ""


def flag_file(code: str) -> str:
    """File name of the flag of a code ("EN" -> "en.png"), '' when there is none."""
    return f"{code.lower()}.png" if code in FLAGS else ""


def name_of(code: str) -> str:
    """ "EN" -> "English" ('' when unknown)."""
    return NAMES.get(code, "")
