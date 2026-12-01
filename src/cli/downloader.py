"""Album downloader script.

This module provides functionality to download an album from a given URL while tracking
progress and logging events. It initializes necessary managers for live updates and
handles command-line execution.

Usage:
    python -m src.cli.downloader <album_url>
"""

from __future__ import annotations

import os

import logging
import random
import re
import sys
import threading
from pathlib import Path
from urllib.parse import urlparse

from src import hitomi, languages, nhentai, stats, tags as tag_utils, throttle
from src.downloader.album_downloader import AlbumDownloader
from src.downloader.hitomi_downloader import HitomiAlbumDownloader
from src.downloader.nhentai_downloader import NHentaiAlbumDownloader
from src.config import DEFAULT_IMAGE_FORMAT, FAILED_URLS_FILE
from src.cli import PROJECT_ROOT
from src.file_utils import append_session_banner, read_file, write_file
from src.general_utils import (
    clear_terminal, create_session, fetch_page, has_account_cookies, validate_gallery_url,
)
from src.managers.live_manager import LiveManager
from src.managers.log_manager import LoggerTable
from src.managers.progress_manager import ProgressManager


def _normalize_album_url(url: str) -> str:
    """Normalize album URL by stripping whitespace and ensuring trailing slash."""
    url = url.strip()
    if not url:
        return ""
    if nhentai.gallery_id(url):
        return nhentai.canonical_url(url)  # also turns a reader link /g/<id>/7/ into the gallery
    if hitomi.gallery_id(url):
        return hitomi.canonical_url(url)  # reader / title links -> /galleries/<id>.html
    try:
        parsed = urlparse(url)
        if parsed.scheme and parsed.netloc and "/g/" in parsed.path:
            path = parsed.path if parsed.path.endswith("/") else f"{parsed.path}/"
            return f"{parsed.scheme}://{parsed.netloc}{path}"
    except Exception:
        pass
    return url


def _album_key(url: str) -> str | None:
    """Extract a canonical album key: the gallery id (e.g. '2068624').

    The id alone identifies a gallery, so the same album is recognised even if one copy
    of the link has a mistyped or truncated token, or uses the other domain.
    nhentai galleries get an "nh" prefix ('nh694850') and hitomi ones a "hi" prefix
    ('hi3105447'): their ids are different series.
    """
    nh_id = nhentai.gallery_id(url)
    if nh_id:
        return f"nh{nh_id}"
    hi_id = hitomi.gallery_id(url)
    if hi_id:
        return f"hi{hi_id}"
    try:
        parsed = urlparse(url)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] == "g" and parts[1].isdigit():
            return parts[1]
    except Exception:
        pass
    return None


def _dedupe_keep_order(urls: list[str]) -> list[str]:
    """Return URLs deduplicated while preserving insertion order and album uniqueness.

    When the same gallery appears twice, a well-formed link wins over a malformed one
    (e.g. a token missing a character), whatever their order.
    """
    seen_urls: set[str] = set()
    key_position: dict[str, int] = {}
    output: list[str] = []

    for raw_url in urls:
        norm_url = _normalize_album_url(raw_url)
        if not norm_url or norm_url in seen_urls:
            continue
        seen_urls.add(norm_url)
        key = _album_key(norm_url)
        if key:
            if key in key_position:
                idx = key_position[key]
                if validate_gallery_url(output[idx]) and not validate_gallery_url(norm_url):
                    output[idx] = norm_url  # replace the broken copy with the good one
                continue
            key_position[key] = len(output)
        output.append(norm_url)
    return output


# ---------------------------------------------------------------------------
# List lines:  STATUS SITE LANG | TAG | IMAGES | TITLE | LINK
# ---------------------------------------------------------------------------
# URLs.txt, the batch list and failed_downloads.txt show one gallery per line, in columns:
#
#     ✅ EHENTAI  JA |              |  35 | [Artist] Gallery title | https://e-hentai.org/g/1908257/7261eadc3e/
#     ✅ NHENTAI  EN |   NETORARE   | 123 | [Artist] Other title | https://nhentai.net/g/694850/
#     ✅ HITOMI   KO |              |  28 | Third title | https://hitomi.la/galleries/3105447.html
#     ❌ EXHENTAI    |              |  -  | https://exhentai.org/g/4077626/00cb5bea6/ — invalid link | <same link>
#
#   STATUS  ✅ = the gallery page was read correctly, ❌ = it could not be read
#   SITE    EHENTAI / EXHENTAI / NHENTAI / HITOMI (the windows show the site logo instead)
#   LANG    language of the gallery (src.languages: JA, EN, ZH...; blank when unknown); the
#           windows show its flag instead
#   TAG     the favorite tag of the gallery with the highest priority (blank if none); the
#           column is as wide as the longest favorite label
#   IMAGES  number of images (pages) of the gallery ('-' when unknown)
#   TITLE   gallery title; the link followed by a short reason when the link is ❌
#   LINK    the gallery URL (always the last column)
#
# The windows hide only the LINK: it is still there for downloads, Retry and the log.
# The program fills these columns in itself (Verify Links / after a download). A plain URL
# per line is also accepted, as are the older "✅ SITE | TAG | IMAGES | TITLE | LINK" (no LANG),
# "✅ SITE | [TAG |] TITLE | IMAGES | LINK",
# "GOOD | 35 | title | URL" and "URL  # title" forms.

_LEGACY_LINE_RE = re.compile(r"^(\S+)(?:\s+#\s*(.*))?$")
_STATUS_VALUES = ("GOOD", "BAD")
STATUS_ICONS = {"GOOD": "✅", "BAD": "❌"}
_ICON_STATUS = {icon: status for status, icon in STATUS_ICONS.items()}
SITE_NAMES = ("EHENTAI", "EXHENTAI", "NHENTAI", "HITOMI")
PROBLEM_SEP = " — "  # between the link and the reason in the TITLE column of a ❌ line

# What is known about each gallery, keyed by gallery id (see _album_key):
# {"title": str, "images": int, "status": "GOOD"/"BAD", "problem": str, "tags": [...], "badge": str,
#  "lang": str}
_gallery_info: dict[str, dict] = {}


def _name_key(url: str) -> str:
    """Key used to store gallery info: the gallery id, or the normalized URL."""
    return _album_key(url) or _normalize_album_url(url)


def site_name(url: str) -> str:
    """EHENTAI / EXHENTAI / NHENTAI / HITOMI from a gallery link."""
    host = (url or "").lower()
    if "nhentai" in host:
        return "NHENTAI"
    if "hitomi.la" in host:
        return "HITOMI"
    if "exhentai" in host:
        return "EXHENTAI"
    return "EHENTAI"


def remember_gallery_info(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    url: str,
    title: str | None = None,
    images: int | None = None,
    status: str | None = None,
    problem: str | None = None,
    tags: list[str] | None = None,
    badge: str | None = None,
    lang: str | None = None,
) -> None:
    """Store what is known about a gallery (only the given, non-empty values are updated)."""
    if not url:
        return
    info = _gallery_info.setdefault(_name_key(url), {})
    if title and title.strip():
        info["title"] = " ".join(title.split())  # one line, single spaces
    if images:
        info["images"] = int(images)
    if status in _STATUS_VALUES:
        info["status"] = status
    if problem:
        info["problem"] = problem
    if tags:
        info["tags"] = list(tags)
        tag_utils.record_gallery(_name_key(url), tags)  # listed in Settings → Favorite tags…
    if badge is not None and "tags" not in info:
        info["badge"] = badge
    if lang and languages.is_code(lang):
        info["lang"] = lang


def remember_gallery_name(url: str, name: str) -> None:
    """Remember the title of a gallery so it can be shown in lists and errors."""
    remember_gallery_info(url, title=name)


def gallery_name(url: str) -> str:
    """Return the known title of a gallery, or '' if it was never seen."""
    return _gallery_info.get(_name_key(url), {}).get("title", "") if url else ""


def gallery_status(url: str) -> str:
    """Return "GOOD" / "BAD" if the link was already checked, or '' if never checked."""
    return _gallery_info.get(_name_key(url), {}).get("status", "") if url else ""


def gallery_tags(url: str) -> list[str]:
    """Tags of a gallery: read in this session, or remembered from an earlier one ([] if unknown)."""
    if not url:
        return []
    info = _gallery_info.get(_name_key(url), {})
    return list(info.get("tags") or tag_utils.cached_tags(_name_key(url)))


def gallery_badge(url: str) -> str:
    """Favorite-tag column of a gallery: the favorite with the highest priority ('' when none)."""
    tags = gallery_tags(url)
    if tags:
        return tag_utils.badge_for(tags)
    return _gallery_info.get(_name_key(url), {}).get("badge", "") if url else ""


def gallery_language(url: str) -> str:
    """Language code of a gallery ("EN", "JA"...; '' when unknown): from its tags, else from its line."""
    if not url:
        return ""
    code = languages.from_tags(gallery_tags(url), site_name(url))
    return code or _gallery_info.get(_name_key(url), {}).get("lang", "")


def gallery_key(url: str) -> str:
    """Key that identifies a gallery (its id), used to spot duplicate links."""
    return _name_key(url) if url else ""


def describe_gallery(url: str) -> str:
    """Return '"Title" (url)' when the title is known, otherwise just the URL."""
    name = gallery_name(url)
    return f'"{name}" ({url})' if name else url


def short_problem(error_text: str) -> str:
    """Turn a long error message into a few words for the TITLE column of a BAD line."""
    text = (error_text or "").lower()
    if "invalid gallery url" in text or "key missing" in text or "incomplete link" in text:
        return "invalid link"
    if "invalid hitomi url" in text or "invalid nhentai url" in text:
        return "invalid link"
    if "anime (video)" in text:
        return "video gallery (no images)"
    if "removed" in text or "unavailable" in text or "does not exist" in text:
        return "gallery removed or unavailable"
    if "banned" in text:
        return "IP temporarily banned"
    if "cloudflare" in text:
        return "nhentai browser check (cf_clearance cookie)"
    if "cookie" in text or "exhentai access" in text or "sad panda" in text:
        return "ExHentai access denied (cookies)"
    if "rate limit" in text:
        return "rate limit"
    if "connection problem" in text or "server unreachable" in text or "not reachable" in text:
        return "site not reachable (network)"
    return "gallery page not readable"


_COUNT_RE = re.compile(r"^(\d+|-)$")


def parse_table_line(line: str) -> dict | None:
    """Columns of a list line, or None when it is a plain URL / comment / blank line.

    Returns {"status", "site", "lang", "badge", "title", "problem", "images", "url"}; status
    is "GOOD" / "BAD", lang a code such as "EN" ('' when unknown), images is an int
    (0 = unknown), title is '' for a ❌ line.
    """
    text = line.strip()
    if not text or text.startswith("#"):
        return None
    parts = text.split("|")
    if len(parts) < 4:
        return None
    head = parts[0].split()
    if head and head[0] in _ICON_STATUS:
        status = _ICON_STATUS[head[0]]
        site = head[1].upper() if len(head) > 1 and head[1].upper() in SITE_NAMES else ""
        lang = head[2].upper() if len(head) > 2 and languages.is_code(head[2].upper()) else ""
        url = parts[-1].strip()
        if len(parts) >= 5 and _COUNT_RE.match(parts[2].strip()):
            # "✅ SITE | TAG | IMAGES | TITLE | LINK"
            badge, count = parts[1].strip(), parts[2].strip()
            title = "|".join(parts[3:-1]).strip()
        else:
            # 2.1.0 first form: "✅ SITE | [TAG |] TITLE | IMAGES | LINK" (tag exactly 12 wide)
            middle = parts[1:-2]
            badge = ""
            if len(middle) >= 2 and len(middle[0]) == 12 and middle[0].strip() \
                    and middle[0] == middle[0].upper():
                badge = middle[0].strip()
                middle = middle[1:]
            title = "|".join(middle).strip()
            count = parts[-2].strip()
    # Older form: "GOOD | IMAGES | TITLE | LINK"
    elif parts[0].strip().upper() in _STATUS_VALUES:
        status = parts[0].strip().upper()
        site, badge, lang = "", "", ""
        count = parts[1].strip()
        title = "|".join(parts[2:-1]).strip()  # a title may itself contain '|'
        url = parts[-1].strip()
        if title.startswith("(") and title.endswith(")"):  # "(reason)" of a BAD line
            title = PROBLEM_SEP + title[1:-1]
    else:
        return None
    problem = ""
    rest = title[len(url):] if url and title.startswith(url) else (
        title if title.startswith(PROBLEM_SEP) else None)
    if rest is not None:  # "<link> — <reason>": no title known
        rest, sep = rest.strip(), PROBLEM_SEP.strip()
        problem = rest[len(sep):].strip() if rest.startswith(sep) else ""
        title = ""
    return {
        "status": status, "site": site or site_name(url), "lang": lang, "badge": badge, "title": title,
        "problem": problem, "images": int(count) if count.isdigit() else 0, "url": url,
    }


def parse_url_line(line: str) -> tuple[str, str]:
    """Split a list line into (url, title). Blank and '#' comment lines give ('', '').

    Understands "✅ SITE | TAG | TITLE | IMAGES | LINK", the older "GOOD | IMAGES | TITLE |
    LINK", "URL  # title" and a bare URL. What the line says about the gallery (status,
    image count, title, favorite tag) is remembered.
    """
    text = line.strip()
    if not text or text.startswith("#"):
        return "", ""

    # The first column alone identifies a table line: a bare URL never starts with ✅/❌/GOOD/BAD.
    # (Do not require '://' in the last column, or a ❌ line holding a broken link such as
    # "❌ EHENTAI | v — invalid link | - | v" would be read back as something else.)
    columns = parse_table_line(text)
    if columns:
        url = columns["url"]
        remember_gallery_info(
            url, title=columns["title"], status=columns["status"], images=columns["images"] or None,
            problem=columns["problem"] or None, badge=columns["badge"], lang=columns["lang"] or None,
        )
        return url, columns["title"]

    match = _LEGACY_LINE_RE.match(text)
    if not match:
        return text.split()[0], ""
    url, title = match.group(1), (match.group(2) or "").strip()
    remember_gallery_info(url, title=title)
    return url, title


def line_columns(url: str) -> dict:
    """What a list shows for a gallery: status, site, language, favorite tag, title (or link), images."""
    info = _gallery_info.get(_name_key(url), {}) if url else {}
    status = info.get("status") or ("GOOD" if info.get("title") else "")
    title = info.get("title", "")
    problem = info.get("problem", "")
    if not title:
        title = f"{url}{PROBLEM_SEP}{problem}" if problem and status == "BAD" else url
    return {
        "status": status, "icon": STATUS_ICONS.get(status, ""), "site": site_name(url),
        "lang": gallery_language(url), "badge": gallery_badge(url), "title": title, "images": info.get("images", 0), "url": url,
    }


def format_url_line(url: str, name: str = "") -> str:
    """Build a list line "✅ SITE LANG | TAG | IMAGES | TITLE | LINK" from what is known about the gallery.

    A link the program knows nothing about yet stays a bare URL.
    """
    if name:
        remember_gallery_info(url, title=name)
    info = _gallery_info.get(_name_key(url), {})
    if not info or not (info.get("status") or info.get("title")):
        return url
    cols = line_columns(url)
    status = cols["status"] or "BAD"
    images = str(cols["images"]) if cols["images"] else "-"
    pad = max(0, 5 - len(images))
    images = " " * ((pad + 1) // 2) + images + " " * (pad // 2)  # centred (an odd space goes left)
    width = max(tag_utils.badge_width(), len(cols["badge"]))
    return (f"{STATUS_ICONS[status]} {cols['site']:<8} {cols['lang']:<2} |{cols['badge']:^{width + 2}}|{images}| "
            f"{cols['title']} | {url}")


def normalize_line(line: str) -> str:
    """A list line in the current format (older table forms are rewritten; others unchanged)."""
    url, _ = parse_url_line(line)
    if url and parse_table_line(line):
        return format_url_line(url)
    return line


def estimate_list_images(lines: list[str]) -> dict:
    """Estimate how many images the link lines will download, from what the list says.

    Only verified lines ("✅ SITE | Title | 24 | link") carry an image count. A second link
    to the same gallery is counted once (the batch skips it). Returns a dict with:
        images     – sum of the known image counts
        known      – GOOD galleries with a known image count
        unverified – links not checked yet (or GOOD with unknown size)
        bad        – links found BAD by the check (they will not be downloaded)
    """
    result = {"images": 0, "known": 0, "unverified": 0, "bad": 0}
    seen: set[str] = set()
    for line in lines:
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        columns = parse_table_line(text)
        if columns:
            url, status, count = columns["url"], columns["status"], str(columns["images"])
        else:
            url, status, count = text.split()[0], "", ""
        key = gallery_key(url)
        if key in seen:
            continue
        seen.add(key)
        if status == "BAD":
            result["bad"] += 1
        elif status == "GOOD" and count.isdigit() and int(count) > 0:
            result["images"] += int(count)
            result["known"] += 1
        else:
            result["unverified"] += 1
    return result


def sort_lines_by_size(lines: list[str]) -> list[str] | None:
    """Reorder the link lines by site, then size: E-Hentai / ExHentai first, then nhentai, then
    hitomi, and in each group the galleries with fewer images first.

    Each site has its own download lane, so with this order every lane goes down the list
    one line after another. Blank and '#' comment lines stay where they are; link lines are
    redistributed over the remaining positions. In each site group: GOOD galleries by image
    count (smallest first), then GOOD ones with unknown size, then BAD/unchecked links. Ties
    keep their original order. Returns None when the list is already in that order.
    """
    slots, links = [], []
    for idx, line in enumerate(lines):
        url, _ = parse_url_line(line)
        if not url:
            continue
        info = _gallery_info.get(_name_key(url), {})
        status = info.get("status") or ("GOOD" if info.get("title") else "")
        images = info.get("images") or 0
        group = 1 if nhentai.is_nhentai_url(url) else 2 if hitomi.is_hitomi_url(url) else 0
        if status == "GOOD" and images:
            key = (group, 0, images)
        elif status == "GOOD":
            key = (group, 1, 0)
        else:
            key = (group, 2, 0)
        slots.append(idx)
        links.append((key, len(links), line))
    ordered = sorted(links)
    if [pos for _, pos, _ in ordered] == list(range(len(links))):
        return None
    result = list(lines)
    for slot, (_, _, line) in zip(slots, ordered):
        result[slot] = line
    return result


def find_duplicates(urls: list[str]) -> list[tuple[int, int]]:
    """Find links that point to a gallery already listed.

    Returns (duplicate_index, kept_index) pairs. For each gallery the kept link is the
    first well-formed one (a malformed copy, e.g. with a truncated token, is never kept
    when a valid one exists).
    """
    kept: dict[str, int] = {}
    for idx, url in enumerate(urls):
        key = _album_key(url) or _normalize_album_url(url)
        if not key:
            continue
        if key not in kept:
            kept[key] = idx
        elif validate_gallery_url(urls[kept[key]]) and not validate_gallery_url(url):
            kept[key] = idx
    pairs = []
    for idx, url in enumerate(urls):
        key = _album_key(url) or _normalize_album_url(url)
        if key and kept[key] != idx:
            pairs.append((idx, kept[key]))
    return pairs


def verify_gallery(url: str, session=None) -> dict:
    """Check a gallery link without downloading it.

    Returns a dict with:
        ok      – True if the gallery page could be read
        error   – why it failed ('' when ok)
        title   – gallery title ('' if unknown)
        images  – number of images (0 if unknown)
        domain  – site that will actually be used (e-hentai.org / exhentai.org / nhentai.net / hitomi.la)
        note    – extra info, e.g. that the other domain was used as a fallback
    """
    result = {"url": url, "ok": False, "error": "", "title": "", "images": 0, "domain": "", "note": "",
              "tags": []}
    url_error = validate_gallery_url(url)
    if url_error:
        result["error"] = url_error
        remember_gallery_info(url, status="BAD", problem=short_problem(url_error))
        return result

    if nhentai.is_nhentai_url(url):
        return _verify_nhentai(url, result)
    if hitomi.is_hitomi_url(url):
        return _verify_hitomi(url, result)

    try:
        soup = fetch_page(_normalize_album_url(url), session=session or create_session())
    except Exception as err:
        result["error"] = str(err)
        remember_gallery_info(url, status="BAD", problem=short_problem(str(err)))
        return result

    fetched = getattr(soup, "fetched_url", url)
    requested_domain = urlparse(url).netloc.lower()
    result["domain"] = urlparse(fetched).netloc.lower()
    if result["domain"] != requested_domain:
        result["note"] = f"{requested_domain} did not answer correctly, {result['domain']} will be used"

    result["tags"] = tag_utils.from_ehentai_soup(soup)
    title_tag = soup.find("h1", {"id": "gn"}) or soup.find("h1", {"id": "gj"})
    result["title"] = title_tag.get_text(strip=True) if title_tag else ""
    match = re.search(r"(\d[\d,]*)\s*pages?", soup.get_text(" "), re.IGNORECASE)
    if match:
        result["images"] = int(match.group(1).replace(",", ""))
    result["ok"] = bool(result["title"])
    if not result["ok"]:
        result["error"] = "The page was loaded but no gallery title was found."
    remember_gallery_info(
        url,
        title=result["title"],
        images=result["images"],
        status="GOOD" if result["ok"] else "BAD",
        problem=None if result["ok"] else "no gallery title found",
        tags=result["tags"],
    )
    return result


_nhentai_session = None


def _verify_nhentai(url: str, result: dict) -> dict:
    """verify_gallery() for nhentai links (one API request, own session and cookies)."""
    global _nhentai_session  # pylint: disable=global-statement
    if _nhentai_session is None:
        _nhentai_session = nhentai.create_nhentai_session()
    result["domain"] = nhentai.NHENTAI_HOST
    try:
        info = nhentai.fetch_gallery_info(url, session=_nhentai_session)
    except Exception as err:  # pylint: disable=broad-except
        result["error"] = str(err)
        remember_gallery_info(url, status="BAD", problem=short_problem(str(err)))
        return result
    result.update(ok=True, title=info["title"], images=len(info["pages"]), tags=tag_utils.from_nhentai_info(info))
    remember_gallery_info(url, title=info["title"], images=result["images"], status="GOOD", tags=result["tags"])
    return result


_hitomi_session = None


def _verify_hitomi(url: str, result: dict) -> dict:
    """verify_gallery() for hitomi links (one request for the gallery data, own session)."""
    global _hitomi_session  # pylint: disable=global-statement
    if _hitomi_session is None:
        _hitomi_session = hitomi.create_hitomi_session()
    result["domain"] = hitomi.HITOMI_HOST
    try:
        info = hitomi.fetch_gallery_info(url, session=_hitomi_session)
    except Exception as err:  # pylint: disable=broad-except
        result["error"] = str(err)
        remember_gallery_info(url, status="BAD", problem=short_problem(str(err)))
        return result
    result.update(ok=True, title=info["title"], images=len(info["pages"]), tags=tag_utils.from_hitomi_info(info))
    remember_gallery_info(url, title=info["title"], images=result["images"], status="GOOD", tags=result["tags"])
    return result


def create_album_downloader(url: str, **kwargs) -> AlbumDownloader:
    """Return the downloader for the site of the link (E-Hentai / ExHentai, nhentai or hitomi)."""
    if nhentai.is_nhentai_url(url):
        return NHentaiAlbumDownloader(url=url, **kwargs)
    if hitomi.is_hitomi_url(url):
        return HitomiAlbumDownloader(url=url, **kwargs)
    return AlbumDownloader(url=url, **kwargs)


def courtesy_pause() -> None:
    """Short random pause between requests to different galleries (anti rate-limit)."""
    throttle.sleep(random.uniform(0.5, 1.5))  # noqa: S311


def _is_retryable_link(url: str) -> bool:
    """True if the text looks like a web link at all.

    Text that is not even a link (e.g. a stray "v" typed into the list) can never be
    downloaded, so it is not kept in failed_downloads.txt for Retry Failed.
    """
    return "://" in (url or "")


def load_failed_entries() -> list[tuple[str, str]]:
    """Load (url, name) pairs from failed_downloads.txt."""
    if not Path(FAILED_URLS_FILE).exists():
        return []
    entries = []
    for line in read_file(FAILED_URLS_FILE):
        url, name = parse_url_line(line)
        if _is_retryable_link(url):
            remember_gallery_name(url, name)
            entries.append((url, name))
    return entries


def load_failed_urls() -> list[str]:
    """Load failed album URLs from disk if the file exists."""
    return _dedupe_keep_order([url for url, _ in load_failed_entries()])


# Albums of different sites can finish at the same moment (one download lane per site):
# failed_downloads.txt is read, changed and written back under this lock.
_failed_lock = threading.RLock()


def save_failed_urls(urls: list[str]) -> None:
    """Persist failed album URLs for future retries, each followed by its gallery name if known."""
    with _failed_lock:
        _save_failed_urls(urls)


def _save_failed_urls(urls: list[str]) -> None:
    """save_failed_urls() without the lock."""
    normalized = _dedupe_keep_order([url for url in urls if _is_retryable_link(url.strip())])
    content = "\n".join(format_url_line(url) for url in normalized)
    if content:
        content += "\n"
    write_file(FAILED_URLS_FILE, content)


def update_failed_url(url: str, has_failures: bool) -> None:
    """Add or remove an album URL from the failed URL registry."""
    with _failed_lock:
        _update_failed_url(url, has_failures)


def _update_failed_url(url: str, has_failures: bool) -> None:
    """update_failed_url() without the lock."""
    key = _album_key(url)
    current = load_failed_urls()

    if has_failures:
        if key:
            filtered = [item for item in current if _album_key(item) != key]
        else:
            filtered = [item for item in current if _normalize_album_url(item) != _normalize_album_url(url)]
        save_failed_urls(filtered + [url])
        return

    if key:
        save_failed_urls([item for item in current if _album_key(item) != key])
    else:
        save_failed_urls([item for item in current if _normalize_album_url(item) != _normalize_album_url(url)])


def download_album(
    url: str,
    live_manager: LiveManager,
    image_format: str = DEFAULT_IMAGE_FORMAT,
    rename_sequential: bool | None = None,
    name_hint: str = "",
    create_cbz: bool | None = None,
) -> tuple[bool, list[str]]:
    """Download an album using the provided live manager.

    name_hint is the gallery name already known for this link (e.g. from URLs.txt), used
    in error messages when the gallery page itself cannot be read.

    Returns:
        (success, failed_items) – success is True when nothing failed,
        failed_items is the list of picture-page / download URLs that failed.
        The gallery title, once known, is available with gallery_name(url).
    """
    outages = throttle.network_outages()
    result = _download_album_once(url, live_manager, image_format, rename_sequential, name_hint, create_cbz)
    if not result[0] and (throttle.network_outages() != outages or not throttle.is_online()):
        # The gallery failed while the internet connection was down: once it is back, try again
        throttle.wait_while_paused()
        live_manager.update_log("Connection check",
                                "The internet connection was lost during this gallery: trying it again.")
        result = _download_album_once(url, live_manager, image_format, rename_sequential, name_hint, create_cbz)
    return result


def _download_album_once(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    url: str,
    live_manager: LiveManager,
    image_format: str,
    rename_sequential: bool | None,
    name_hint: str,
    create_cbz: bool | None,
) -> tuple[bool, list[str]]:
    """download_album() without the second try after a connection loss."""
    failed_items: list[str] = []
    album_downloader = None
    remember_gallery_name(url, name_hint)
    if not (nhentai.is_nhentai_url(url) or hitomi.is_hitomi_url(url)) and not has_account_cookies():
        live_manager.update_log(
            "WARNING",
            "No ExHentai account cookies set (ipb_member_id, ipb_pass_hash, igneous): "
            "ExHentai links and galleries removed from E-Hentai will fail. "
            "Add them from the Account / Cookies window.",
        )
    try:
        album_downloader = create_album_downloader(
            url,
            live_manager=live_manager,
            image_format=image_format,
            rename_sequential=rename_sequential,
            create_cbz=create_cbz,
        )
        remember_gallery_info(
            url,
            title=album_downloader.clean_album_name,
            images=album_downloader.total_images,
            status="GOOD",
            tags=album_downloader.gallery_tags,
        )
        badge = tag_utils.badge_for(album_downloader.gallery_tags)
        folder = tag_utils.folder_for(album_downloader.gallery_tags)
        if badge:
            live_manager.update_log(
                "Favorite tag",
                f"{badge}" + (f" → saved in the \"{folder}\" folder" if folder else ""),
            )
        stats.album_started()
        try:
            with live_manager.live:
                failed_items = album_downloader.download_album()
                live_manager.stop()
        finally:
            stats.album_finished()
        has_failures = bool(failed_items)
        if not has_failures and not album_downloader.skipped_complete and album_downloader.images_downloaded:
            stats.add_gallery(album_downloader.stats_site, album_downloader.gallery_tags)
        update_failed_url(url, has_failures)
        return not has_failures, failed_items

    except KeyboardInterrupt:
        sys.exit(1)
    except Exception as exc:
        logging.error("Failed to process album %s — %s", describe_gallery(url), exc)
        # The gallery page itself could not be used: mark the link BAD with a short reason
        if not gallery_name(url):
            remember_gallery_info(url, status="BAD", problem=short_problem(str(exc)))
        update_failed_url(url, has_failures=True)
        return False, failed_items
    finally:
        if album_downloader is not None:
            album_downloader.close()  # free the connections of this gallery at once


def initialize_managers() -> LiveManager:
    """Initialize and returns the managers for progress tracking and logging."""
    progress_manager = ProgressManager(task_name="Album", item_description="Page")
    logger_table = LoggerTable()
    return LiveManager(progress_manager, logger_table)


def main() -> None:
    """Run the album downloader."""
    if len(sys.argv) != 2:
        message = "Usage (from the project folder): python -m src.cli.downloader <album_url>"
        logging.error(message)
        sys.exit(1)

    clear_terminal()
    url = sys.argv[1]
    append_session_banner(f"SINGLE CLI START (src.cli.downloader: {url})")
    live_manager = initialize_managers()
    ok, _ = download_album(url, live_manager)
    append_session_banner(f"SINGLE CLI END (src.cli.downloader: {url}) - Result: {'OK' if ok else 'ERRORS'}")


if __name__ == "__main__":
    os.chdir(PROJECT_ROOT)  # Downloads/, cookies.json, ... live in the project folder
    main()
