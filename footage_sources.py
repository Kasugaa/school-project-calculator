"""Permitted Multi-Source Footage Acquisition, Official API Adapters, Rate Budgets, and 24h Search Cache."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
SEARCH_CACHE_PATH = BASE_DIR / ".cache" / "footage_search_cache.json"
CACHE_TTL_SECONDS = 86400  # Respects Pixabay's mandatory 24h caching rule & saves quota everywhere

SOURCE_POLICIES: dict[str, dict[str, Any]] = {
    "wikimedia_commons": {
        "name": "Wikimedia Commons",
        "docs_url": "https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia",
        "api_supported": True,
        "requires_key": False,
        "rate_limit": "Polite User-Agent; anonymous read allowed",
        "commercial_rule": "Per-file verification required (permit CC0/PD/CC-BY; exclude NC/ND)",
        "default_attribution_required": True,
    },
    "archive_org": {
        "name": "Internet Archive",
        "docs_url": "https://archive.org/services/docs/api/metadata.html",
        "api_supported": True,
        "requires_key": False,
        "rate_limit": "Polite concurrency; verify MDAPI item rights",
        "commercial_rule": "Per-item verification required (Public Domain / CC0 / Prelinger PD)",
        "default_attribution_required": False,
    },
    "pexels": {
        "name": "Pexels Video API",
        "docs_url": "https://www.pexels.com/api/documentation/",
        "api_supported": True,
        "requires_key": True,
        "env_key": "PEXELS_API_KEY",
        "rate_limit": "200 requests/hour, 20,000 requests/month default",
        "commercial_rule": "Commercial integration permitted under Pexels license (no standalone resale)",
        "default_attribution_required": False,
    },
    "pixabay": {
        "name": "Pixabay Video API",
        "docs_url": "https://pixabay.com/api/docs/",
        "api_supported": True,
        "requires_key": True,
        "env_key": "PIXABAY_API_KEY",
        "rate_limit": "100 requests/60s, strict 24h cache required, no mass bulk downloads",
        "commercial_rule": "Commercial integration permitted under Pixabay license",
        "default_attribution_required": False,
    },
    "coverr": {
        "name": "Coverr Video API",
        "docs_url": "https://api.coverr.co/docs/",
        "api_supported": True,
        "requires_key": True,
        "env_key": "COVERR_API_KEY",
        "rate_limit": "50 requests/hour on Free Demo API",
        "commercial_rule": "Commercial permitted; Free Demo requires visible 'Videos by Coverr' link; no AI training",
        "default_attribution_required": True,
    },
    "national_archives": {
        "name": "US National Archives (NARA)",
        "docs_url": "https://www.archives.gov/research/catalog/help/api",
        "api_supported": True,
        "requires_key": True,
        "env_key": "NARA_API_KEY",
        "rate_limit": "10,000 queries/month per key",
        "commercial_rule": "Predominantly Public Domain; verify absence of donor/third-party restrictions",
        "default_attribution_required": False,
    },
    "dvids": {
        "name": "DVIDS",
        "docs_url": "https://www.dvidshub.net/about/faq",
        "api_supported": True,
        "requires_key": True,
        "env_key": "DVIDS_API_KEY",
        "rate_limit": "Free registered API key required",
        "commercial_rule": "Official DoD public domain works unless third-party copyright noted (no endorsement)",
        "default_attribution_required": False,
    },
    "usgs_multimedia": {
        "name": "USGS Multimedia Gallery",
        "docs_url": "https://www.usgs.gov/products/multimedia-gallery",
        "api_supported": False,
        "requires_key": False,
        "rate_limit": "Manual / RSS import workflow (no bulk scraping)",
        "commercial_rule": "US Government Work Public Domain unless third-party credit noted",
        "default_attribution_required": False,
    },
    "mixkit": {
        "name": "Mixkit",
        "docs_url": "https://mixkit.co/license/",
        "api_supported": False,
        "requires_key": False,
        "rate_limit": "No official API — manual curated import workflow only",
        "commercial_rule": "Item-specific: Free License (commercial OK) vs Restricted License (personal/edu only)",
        "default_attribution_required": False,
    },
    "owned_drive": {
        "name": "Google Drive & Owned Product Footage",
        "docs_url": "",
        "api_supported": True,
        "requires_key": False,
        "rate_limit": "Existing Drive API / public folder",
        "commercial_rule": "100% owned commercial rights",
        "default_attribution_required": False,
    },
}

_SESSION_BUDGET: dict[str, int] = {}
_MAX_SESSION_REQUESTS = {"pexels": 15, "pixabay": 12, "coverr": 8, "wikimedia_commons": 15, "archive_org": 15}


def _load_search_cache(path: Path = SEARCH_CACHE_PATH) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_search_cache(cache: dict[str, Any], path: Path = SEARCH_CACHE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, indent=2) + "\n", encoding="utf-8")


def _budget_ok(source: str) -> bool:
    used = int(_SESSION_BUDGET.get(source, 0))
    cap = int(_MAX_SESSION_REQUESTS.get(source, 10))
    if used >= cap:
        return False
    _SESSION_BUDGET[source] = used + 1
    return True


def _is_commercial_license_string(license_text: str) -> tuple[bool, bool]:
    """Return (commercial_ok, attribution_required) after strictly checking license text."""
    low = (license_text or "").lower()
    if any(bad in low for bad in ("noncommercial", "nc-", "-nc", "fair use", "all rights reserved", "restricted", "copyright")):
        if "public domain" not in low and "cc0" not in low:
            return False, True
    if any(bad in low for bad in ("noderivs", "-nd", "nd-")):
        return False, True
    if any(pd in low for pd in ("cc0", "public domain", "pdm", "us government", "gov")):
        return True, False
    if "cc-by" in low or "cc by" in low or "creativecommons.org/licenses/by/" in low or "pexels" in low or "pixabay" in low:
        return True, ("by" in low)
    return False, True


def search_wikimedia_videos(query: str, limit: int = 8, timeout: int = 15) -> list[dict[str, Any]]:
    """Query official Wikimedia Commons Action API for WebM/OGV videos with license metadata (no API key)."""
    if not _budget_ok("wikimedia_commons"):
        return []
    enc = urllib.parse.quote_plus(f"{query.strip()} webm")
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
        f"&gsrnamespace=6&gsrsearch={enc}&gsrlimit={max(4, min(15, limit * 2))}"
        f"&prop=imageinfo&iiprop=url|mime|size|extmetadata"
        f"&iiextmetadatafilter=LicenseShortName|UsageTerms|LicenseUrl|Artist&format=json"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KasugaContinuityStudio/1.0 (https://kasuga.itch.io)"})
        data = json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))
        pages = ((data.get("query") or {}).get("pages") or {}).values()
        results: list[dict[str, Any]] = []
        for pg in pages:
            ii = (pg.get("imageinfo") or [{}])[0]
            file_url = str(ii.get("url") or "").strip()
            mime = str(ii.get("mime") or "").lower()
            size_b = int(ii.get("size") or 0)
            if size_b > 45_000_000:
                continue
            if not file_url or ("video" not in mime and not file_url.lower().endswith((".webm", ".ogv", ".mp4"))):
                continue
            ext = ii.get("extmetadata") or {}
            lic_short = str((ext.get("LicenseShortName") or {}).get("value") or "").strip()
            lic_url = str((ext.get("LicenseUrl") or {}).get("value") or "").strip()
            artist = re.sub(r"<[^>]+>", "", str((ext.get("Artist") or {}).get("value") or "")).strip()
            comm_ok, attr_req = _is_commercial_license_string(f"{lic_short} {lic_url}")
            if not comm_ok:
                continue
            results.append({
                "source": "wikimedia_commons",
                "source_id": f"wm_{pg.get('pageid')}",
                "title": str(pg.get("title") or "").replace("File:", ""),
                "source_url": str(ii.get("descriptionurl") or file_url),
                "download_url": file_url,
                "format": Path(urllib.parse.urlparse(file_url).path).suffix.lower() or ".webm",
                "width": int(ii.get("width") or 0),
                "height": int(ii.get("height") or 0),
                "duration": float(ii.get("duration") or 0.0),
                "license": lic_short or "CC-BY/PD",
                "commercial_permission": True,
                "attribution_required": attr_req,
                "attribution_text": f"{artist} ({lic_short}) via Wikimedia Commons" if artist else f"{lic_short} via Wikimedia Commons",
                "query": query,
            })
            if len(results) >= limit:
                break
        return results
    except Exception:
        return []


def search_archive_org_videos(query: str, limit: int = 5, timeout: int = 15) -> list[dict[str, Any]]:
    """Query Internet Archive public domain / CC0 moving images via official search + MDAPI (no API key)."""
    if not _budget_ok("archive_org"):
        return []
    q_full = urllib.parse.quote_plus(
        f"title:({query.strip()}) AND mediatype:movies AND (licenseurl:*publicdomain* OR licenseurl:*zero* OR licenseurl:*creativecommons.org/licenses/by/* OR collection:prelinger)"
    )
    search_url = (
        f"https://archive.org/advancedsearch.php?q={q_full}"
        f"&fl[]=identifier,title,licenseurl,description&rows={max(1, min(8, limit))}&page=1&output=json"
    )
    try:
        req = urllib.request.Request(search_url, headers={"User-Agent": "KasugaContinuityStudio/1.0"})
        docs = ((json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8")).get("response") or {}).get("docs")) or []
        results: list[dict[str, Any]] = []
        for doc in docs:
            ident = str(doc.get("identifier") or "").strip()
            if not ident or not _budget_ok("archive_org"):
                continue
            md_url = f"https://archive.org/metadata/{ident}"
            md = json.loads(urllib.request.urlopen(urllib.request.Request(md_url, headers={"User-Agent": "KasugaContinuityStudio/1.0"}), timeout=timeout).read().decode("utf-8"))
            meta = md.get("metadata") or {}
            lic = str(meta.get("licenseurl") or doc.get("licenseurl") or "").strip()
            comm_ok, attr_req = _is_commercial_license_string(lic)
            if not comm_ok:
                continue
            files = md.get("files") or []
            mp4_file = next(
                (f for f in files if str(f.get("name") or "").lower().endswith(".mp4") and 100_000 <= int(f.get("size") or 0) <= 60_000_000),
                None,
            )
            if not mp4_file:
                continue
            dl_url = f"https://archive.org/download/{ident}/{urllib.parse.quote(str(mp4_file['name']))}"
            results.append({
                "source": "archive_org",
                "source_id": f"ia_{ident}",
                "title": str(meta.get("title") or doc.get("title") or ident)[:100],
                "source_url": f"https://archive.org/details/{ident}",
                "download_url": dl_url,
                "format": ".mp4",
                "width": int(mp4_file.get("width") or 0),
                "height": int(mp4_file.get("height") or 0),
                "duration": float(mp4_file.get("length") or 0.0),
                "license": lic or "Public Domain",
                "commercial_permission": True,
                "attribution_required": attr_req,
                "attribution_text": f"{meta.get('creator') or 'Internet Archive'} ({lic})",
                "query": query,
            })
        return results
    except Exception:
        return []


def search_pexels_videos(query: str, limit: int = 5, timeout: int = 15) -> list[dict[str, Any]]:
    """Official Pexels Video API adapter (requires PEXELS_API_KEY; 200 req/hr limit)."""
    key = os.getenv("PEXELS_API_KEY", "").strip()
    if not key or not _budget_ok("pexels"):
        return []
    url = f"https://api.pexels.com/videos/search?query={urllib.parse.quote_plus(query)}&per_page={max(1, min(10, limit))}&orientation=portrait"
    try:
        req = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "KasugaContinuityStudio/1.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))
        results: list[dict[str, Any]] = []
        for v in data.get("videos") or []:
            vfiles = sorted(v.get("video_files") or [], key=lambda vf: int(vf.get("width") or 0), reverse=True)
            pick = next((vf for vf in vfiles if 480 <= int(vf.get("width") or 0) <= 1920), vfiles[0] if vfiles else None)
            if not pick:
                continue
            results.append({
                "source": "pexels",
                "source_id": f"px_{v.get('id')}",
                "title": query,
                "source_url": str(v.get("url") or ""),
                "download_url": str(pick.get("link") or ""),
                "format": ".mp4",
                "width": int(pick.get("width") or 0),
                "height": int(pick.get("height") or 0),
                "duration": float(v.get("duration") or 0.0),
                "license": "Pexels License (Commercial OK)",
                "commercial_permission": True,
                "attribution_required": False,
                "attribution_text": f"Video by {(v.get('user') or {}).get('name', 'Pexels Creator')} on Pexels",
                "query": query,
            })
        return results
    except Exception:
        return []


def search_pixabay_videos(query: str, limit: int = 5, timeout: int = 15) -> list[dict[str, Any]]:
    """Official Pixabay Video API adapter (requires PIXABAY_API_KEY; cached >=24h)."""
    key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not key or not _budget_ok("pixabay"):
        return []
    url = f"https://pixabay.com/api/videos/?key={urllib.parse.quote(key)}&q={urllib.parse.quote_plus(query)}&per_page={max(3, min(10, limit))}&safesearch=true"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KasugaContinuityStudio/1.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))
        results: list[dict[str, Any]] = []
        for hit in data.get("hits") or []:
            vids = hit.get("videos") or {}
            pick = vids.get("medium") or vids.get("small") or vids.get("large") or {}
            dl = str(pick.get("url") or "").strip()
            if not dl:
                continue
            results.append({
                "source": "pixabay",
                "source_id": f"pb_{hit.get('id')}",
                "title": str(hit.get("tags") or query),
                "source_url": str(hit.get("pageURL") or ""),
                "download_url": dl,
                "format": ".mp4",
                "width": int(pick.get("width") or 0),
                "height": int(pick.get("height") or 0),
                "duration": float(hit.get("duration") or 0.0),
                "license": "Pixabay License (Commercial OK)",
                "commercial_permission": True,
                "attribution_required": False,
                "attribution_text": f"Video by {hit.get('user', 'Pixabay Creator')} from Pixabay",
                "query": query,
            })
        return results
    except Exception:
        return []


def search_coverr_videos(query: str, limit: int = 5, timeout: int = 15) -> list[dict[str, Any]]:
    """Official Coverr API adapter (requires COVERR_API_KEY; Free Demo requires attribution)."""
    key = os.getenv("COVERR_API_KEY", "").strip()
    if not key or not _budget_ok("coverr"):
        return []
    url = f"https://api.coverr.co/videos?api_key={urllib.parse.quote(key)}&query={urllib.parse.quote_plus(query)}&page_size={max(1, min(10, limit))}&urls=true"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KasugaContinuityStudio/1.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))
        results: list[dict[str, Any]] = []
        for hit in data.get("hits") or []:
            urls = hit.get("urls") or {}
            dl = str(urls.get("mp4") or urls.get("mp4_preview") or "").strip()
            if not dl:
                continue
            results.append({
                "source": "coverr",
                "source_id": f"cv_{hit.get('id')}",
                "title": str(hit.get("title") or query),
                "source_url": f"https://coverr.co/videos/{hit.get('id')}",
                "download_url": dl,
                "format": ".mp4",
                "width": int(hit.get("max_width") or 1280),
                "height": int(hit.get("max_height") or 720),
                "duration": float(hit.get("duration") or 0.0),
                "license": "Coverr Demo API License",
                "commercial_permission": True,
                "attribution_required": True,
                "attribution_text": "Videos by Coverr (https://coverr.co)",
                "query": query,
            })
        return results
    except Exception:
        return []


def search_footage_cached(
    query: str,
    sources: tuple[str, ...] = ("pexels", "pixabay", "coverr", "wikimedia_commons", "archive_org"),
    limit_per_source: int = 4,
    cache_path: Path = SEARCH_CACHE_PATH,
    allow_network: bool = True,
) -> list[dict[str, Any]]:
    """Query multiple permitted video sources with >=24h disk caching to respect rate limits."""
    cache = _load_search_cache(cache_path)
    now = time.time()
    norm_q = " ".join(query.lower().split())
    combined: list[dict[str, Any]] = []
    adapters = {
        "wikimedia_commons": search_wikimedia_videos,
        "archive_org": search_archive_org_videos,
        "pexels": search_pexels_videos,
        "pixabay": search_pixabay_videos,
        "coverr": search_coverr_videos,
    }
    updated = False
    for src in sources:
        ckey = f"{src}:{norm_q}"
        cached = cache.get(ckey)
        if cached and (now - float(cached.get("ts") or 0)) < CACHE_TTL_SECONDS:
            combined.extend(cached.get("results") or [])
            continue
        if not allow_network:
            continue
        fn = adapters.get(src)
        if not fn:
            continue
        hits = fn(query, limit=limit_per_source)
        cache[ckey] = {"ts": now, "results": hits}
        updated = True
        combined.extend(hits)
    if updated:
        _save_search_cache(cache, cache_path)
    return combined


def download_selected_clip(
    candidate: dict[str, Any],
    dest_dir: Path,
    max_bytes: int = 45_000_000,
    timeout: int = 30,
) -> Path | None:
    """Download only a selected, commercially cleared clip (never bulk-download libraries)."""
    if not candidate.get("commercial_permission"):
        return None
    dl_url = str(candidate.get("download_url") or "").strip()
    if not dl_url:
        return None
    ext = str(candidate.get("format") or ".mp4").lower()
    if ext not in {".mp4", ".webm", ".mov", ".mkv", ".ogv"}:
        ext = ".mp4"
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(candidate.get("source_id") or "clip"))
    out_path = dest_dir / f"{safe_id}{ext}"
    if out_path.exists() and out_path.stat().st_size > 4096:
        return out_path
    try:
        req = urllib.request.Request(dl_url, headers={"User-Agent": "KasugaContinuityStudio/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(max_bytes + 1)
        if len(raw) < 4096 or len(raw) > max_bytes:
            return None
        out_path.write_bytes(raw)
        return out_path
    except Exception:
        return None
