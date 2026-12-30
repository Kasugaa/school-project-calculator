"""Central Searchable Footage Coverage Library, Content-Hash Dedup & Metadata Index."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
FOOTAGE_DIR = BASE_DIR / "footage_library"
INDEX_PATH = FOOTAGE_DIR / "footage_index.json"

COVERAGE_CATEGORIES = (
    "people",
    "animals",
    "walking_running",
    "reactions",
    "street_scenes",
    "indoor_scenes",
    "outdoor_scenes",
    "vehicles",
    "objects",
    "food",
    "gaming",
    "comedy",
    "nature",
    "cinematic",
    "product_footage",
    "reaction_clips",
    "miscellaneous",
)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_footage_library_structure(root_dir: Path = FOOTAGE_DIR) -> Path:
    """Create structured footage_library subfolders and metadata index if missing."""
    root_dir.mkdir(parents=True, exist_ok=True)
    for cat in COVERAGE_CATEGORIES:
        (root_dir / cat).mkdir(parents=True, exist_ok=True)
    idx_path = root_dir / "footage_index.json"
    if not idx_path.exists():
        idx_path.write_text(json.dumps({
            "schema_version": 1,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "assets": {},
            "hash_to_id": {},
        }, indent=2) + "\n", encoding="utf-8")
    return idx_path


def load_footage_index(index_path: Path = INDEX_PATH) -> dict[str, Any]:
    ensure_footage_library_structure(index_path.parent)
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("assets", {})
            data.setdefault("hash_to_id", {})
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"schema_version": 1, "assets": {}, "hash_to_id": {}}


def save_footage_index(index: dict[str, Any], index_path: Path = INDEX_PATH) -> None:
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index["updated_at"] = datetime.now(timezone.utc).isoformat()
    index_path.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


def register_footage_asset(
    index: dict[str, Any],
    file_path: Path,
    category: str = "miscellaneous",
    source: str = "manual_import",
    source_url: str = "",
    original_video_url: str = "",
    license_name: str = "owned_commercial",
    commercial_permission: bool = True,
    attribution_required: bool = False,
    attribution_text: str = "",
    model_release_status: str = "unknown",
    property_release_status: str = "unknown",
    analysis: dict[str, Any] | None = None,
    semantics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Register/deduplicate a footage clip with permanent rights, technical, and visual metadata."""
    fhash = file_sha256(file_path) if file_path.exists() else hashlib.sha256(str(file_path).encode()).hexdigest()
    hash_map = index.setdefault("hash_to_id", {})
    assets = index.setdefault("assets", {})
    if fhash in hash_map and hash_map[fhash] in assets:
        existing = assets[hash_map[fhash]]
        existing["file_path"] = str(file_path)
        if analysis:
            existing.update(analysis)
        if semantics:
            existing.update(semantics)
        return existing

    asset_id = f"vid_{fhash[:12]}"
    ana = analysis or {}
    sem = semantics or {}
    entry = {
        "asset_id": asset_id,
        "file_hash": fhash,
        "filename": file_path.name,
        "file_path": str(file_path),
        "category": category if category in COVERAGE_CATEGORIES else "miscellaneous",
        "source": source,
        "source_url": source_url,
        "original_video_url": original_video_url or source_url,
        "download_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "license": license_name,
        "commercial_permission": bool(commercial_permission),
        "attribution_required": bool(attribution_required),
        "attribution_text": attribution_text,
        "model_release_status": model_release_status,
        "property_release_status": property_release_status,
        "duration": float(ana.get("duration") or 0.0),
        "width": int(ana.get("width") or 0),
        "height": int(ana.get("height") or 0),
        "fps": float(ana.get("fps") or 0.0),
        "aspect_ratio": str(ana.get("aspect_ratio") or ""),
        "file_size_bytes": int(ana.get("file_size_bytes") or (file_path.stat().st_size if file_path.exists() else 0)),
        "usable_start_sec": float(ana.get("usable_start_sec") or 0.0),
        "usable_end_sec": float(ana.get("usable_end_sec") or ana.get("duration") or 0.0),
        "brightness": float(ana.get("brightness") or 0.5),
        "contrast": float(ana.get("contrast") or 0.5),
        "saturation": float(ana.get("saturation") or 0.5),
        "dominant_colors": list(ana.get("dominant_colors") or []),
        "screen_direction": str(sem.get("screen_direction") or ana.get("screen_direction") or "static"),
        "motion_score": float(ana.get("motion_score") or 0.0),
        "visual_description": str(sem.get("visual_description") or ""),
        "subjects": list(sem.get("subjects") or []),
        "actions": list(sem.get("actions") or []),
        "objects": list(sem.get("objects") or []),
        "environment": str(sem.get("environment") or ""),
        "location_type": str(sem.get("location_type") or ""),
        "time_of_day": str(sem.get("time_of_day") or "unknown"),
        "weather": str(sem.get("weather") or "unknown"),
        "camera_angle": str(sem.get("camera_angle") or ana.get("camera_angle") or "eye_level"),
        "camera_motion": str(sem.get("camera_motion") or ana.get("camera_motion") or "static"),
        "shot_scale": str(sem.get("shot_scale") or "medium"),
        "lighting": str(sem.get("lighting") or ana.get("lighting") or "neutral"),
        "mood": str(sem.get("mood") or "neutral"),
        "tags": list(sem.get("tags") or []),
        "suitable_situations": list(sem.get("suitable_situations") or []),
        "account_niches": list(sem.get("account_niches") or ["kasuga", "kasujin"]),
        "thumbnail_path": str(ana.get("thumbnail_path") or ""),
        "has_embedded_audio": bool(ana.get("has_embedded_audio", False)),
    }
    assets[asset_id] = entry
    hash_map[fhash] = asset_id
    return entry


def search_footage_library(
    index: dict[str, Any],
    query: str = "",
    location_type: str = "",
    environment: str = "",
    commercial_only: bool = True,
    min_duration: float = 0.8,
) -> list[dict[str, Any]]:
    """Semantic metadata search across locally indexed footage (checks commercial clearance strictly)."""
    q_tokens = {t for t in re.findall(r"[a-z0-9_]+", query.lower()) if len(t) > 1}
    scored: list[tuple[float, dict[str, Any]]] = []
    for asset in (index.get("assets") or {}).values():
        if commercial_only and not asset.get("commercial_permission"):
            continue
        if float(asset.get("duration") or 0) > 0 and float(asset.get("duration") or 0) < min_duration:
            continue
        if location_type and asset.get("location_type") and asset.get("location_type") != location_type:
            continue
        if environment and asset.get("environment") and environment.lower() not in str(asset.get("environment") or "").lower():
            continue
        hay = " ".join([
            str(asset.get("category") or ""),
            str(asset.get("visual_description") or ""),
            str(asset.get("environment") or ""),
            " ".join(asset.get("subjects") or []),
            " ".join(asset.get("actions") or []),
            " ".join(asset.get("objects") or []),
            " ".join(asset.get("tags") or []),
            " ".join(asset.get("suitable_situations") or []),
        ]).lower()
        hits = sum(2.5 for tok in q_tokens if tok in hay) if q_tokens else 1.0
        if hits > 0 or not q_tokens:
            scored.append((hits, asset))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [pair[1] for pair in scored]
