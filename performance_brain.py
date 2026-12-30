"""Account-Specific Instagram Performance Brain (Official Insights API + Explainable Baselines)."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from instagram_client import (
        DEFAULT_API_VERSION,
        fetch_follower_count,
        fetch_media_insights,
        fetch_recent_media,
    )
except ImportError:
    DEFAULT_API_VERSION = "v22.0"
    fetch_follower_count = None
    fetch_media_insights = None
    fetch_recent_media = None

BASE_DIR = Path(__file__).resolve().parent
PERF_DB_PATH = BASE_DIR / "performance_history.json"


def load_performance_db(path: Path = PERF_DB_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": 1, "accounts": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("accounts", {})
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"schema_version": 1, "accounts": {}}


def save_performance_db(db: dict[str, Any], path: Path = PERF_DB_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(db, indent=2) + "\n", encoding="utf-8")


def compute_reel_ratios(rec: dict[str, Any]) -> dict[str, float]:
    """Compute explainable engagement & watch ratios (0 fabricated predictions)."""
    reach = max(1.0, float(rec.get("reach") or rec.get("views") or 1.0))
    return {
        "likes_per_reach": round(float(rec.get("likes") or 0) / reach, 4),
        "shares_per_reach": round(float(rec.get("shares") or 0) / reach, 4),
        "saves_per_reach": round(float(rec.get("saved") or 0) / reach, 4),
        "comments_per_reach": round(float(rec.get("comments") or 0) / reach, 4),
        "avg_watch_sec": round(float(rec.get("ig_reels_avg_watch_time") or 0) / 1000.0, 2),
    }


def sync_account_performance(
    account_name: str,
    ig_user_id: str,
    access_token: str,
    db: dict[str, Any],
    creative_map: dict[str, dict[str, Any]] | None = None,
    api_version: str = DEFAULT_API_VERSION,
) -> dict[str, Any]:
    """Pull supported Reels metrics via Graph API and update account-specific baselines."""
    acct = db.setdefault("accounts", {}).setdefault(account_name, {"followers": 0, "posts": [], "baselines": {}})
    followers = fetch_follower_count(ig_user_id, access_token, api_version)
    if followers > 0:
        acct["followers"] = followers

    media = fetch_recent_media(ig_user_id, access_token, api_version, recent_limit=20)
    existing_by_id = {str(p.get("media_id")): p for p in acct.get("posts") or [] if p.get("media_id")}
    cmap = creative_map or {}

    for m in media:
        mid = str(m.get("id") or "")
        if not mid:
            continue
        ins = fetch_media_insights(mid, access_token, api_version)
        meta = cmap.get(mid) or {}
        row = existing_by_id.get(mid) or {"media_id": mid}
        row.update({
            "timestamp": m.get("timestamp") or row.get("timestamp", ""),
            "likes": int(m.get("like_count") or 0),
            "comments": int(m.get("comments_count") or 0),
            "views": int(ins.get("views", ins.get("plays", row.get("views", 0)))),
            "reach": int(ins.get("reach", row.get("reach", 0))),
            "saved": int(ins.get("saved", row.get("saved", 0))),
            "shares": int(ins.get("shares", row.get("shares", 0))),
            "ig_reels_avg_watch_time": int(ins.get("ig_reels_avg_watch_time", row.get("ig_reels_avg_watch_time", 0))),
            "ig_reels_video_view_total_time": int(ins.get("ig_reels_video_view_total_time", row.get("ig_reels_video_view_total_time", 0))),
            "reels_skip_rate": int(ins.get("reels_skip_rate", row.get("reels_skip_rate", 0))),
            "creative_id": meta.get("creative_id", row.get("creative_id", "")),
            "visual_treatment": meta.get("visual_treatment", row.get("visual_treatment", "")),
            "hook_mechanism": meta.get("hook_mechanism", row.get("hook_mechanism", "")),
            "sonic_identity": meta.get("sonic_identity", row.get("sonic_identity", "")),
            "synced_at": datetime.now(timezone.utc).isoformat(),
        })
        row["ratios"] = compute_reel_ratios(row)
        existing_by_id[mid] = row

    posts = list(existing_by_id.values())[-100:]
    acct["posts"] = posts
    acct["baselines"] = recompute_baselines(posts)
    return acct


def import_manual_insights_csv(
    account_name: str,
    csv_path: Path,
    db: dict[str, Any],
) -> int:
    """Manual fallback importer for metrics exported from Instagram Insights CSV."""
    acct = db.setdefault("accounts", {}).setdefault(account_name, {"followers": 0, "posts": [], "baselines": {}})
    existing_by_id = {str(p.get("media_id")): p for p in acct.get("posts") or [] if p.get("media_id")}
    added = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            mid = str(row.get("media_id") or row.get("id") or "").strip()
            if not mid:
                continue
            rec = {
                "media_id": mid,
                "timestamp": str(row.get("timestamp") or ""),
                "views": int(float(row.get("views") or 0)),
                "reach": int(float(row.get("reach") or 0)),
                "likes": int(float(row.get("likes") or 0)),
                "comments": int(float(row.get("comments") or 0)),
                "shares": int(float(row.get("shares") or 0)),
                "saved": int(float(row.get("saved") or 0)),
                "ig_reels_avg_watch_time": int(float(row.get("avg_watch_ms") or 0)),
                "profile_visits": int(float(row.get("profile_visits") or 0)),
                "visual_treatment": str(row.get("visual_treatment") or ""),
                "hook_mechanism": str(row.get("hook_mechanism") or ""),
                "sonic_identity": str(row.get("sonic_identity") or ""),
            }
            rec["ratios"] = compute_reel_ratios(rec)
            existing_by_id[mid] = rec
            added += 1
    posts = list(existing_by_id.values())[-100:]
    acct["posts"] = posts
    acct["baselines"] = recompute_baselines(posts)
    return added


def recompute_baselines(posts: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute explainable historical averages & winning creative dimensions for an account."""
    if not posts:
        return {"sample_size": 0, "avg_views": 0.0, "avg_watch_sec": 0.0, "by_visual_treatment": {}}
    n = len(posts)
    avg_views = round(sum(float(p.get("views") or 0) for p in posts) / n, 1)
    avg_watch_sec = round(sum(float((p.get("ratios") or {}).get("avg_watch_sec") or 0) for p in posts) / n, 2)
    avg_saves = round(sum(float(p.get("saved") or 0) for p in posts) / n, 2)
    avg_shares = round(sum(float(p.get("shares") or 0) for p in posts) / n, 2)

    by_vis: dict[str, list[dict[str, Any]]] = {}
    for p in posts:
        vt = str(p.get("visual_treatment") or "").strip()
        if vt:
            by_vis.setdefault(vt, []).append(p)
    vis_summary = {
        vt: {
            "count": len(rows),
            "avg_views": round(sum(float(r.get("views") or 0) for r in rows) / len(rows), 1),
            "avg_saves": round(sum(float(r.get("saved") or 0) for r in rows) / len(rows), 2),
        }
        for vt, rows in by_vis.items()
    }
    return {
        "sample_size": n,
        "avg_views": avg_views,
        "avg_watch_sec": avg_watch_sec,
        "avg_saves": avg_saves,
        "avg_shares": avg_shares,
        "by_visual_treatment": vis_summary,
    }
