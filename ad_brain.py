"""Sales-driven Creative Brain for Ad Studio (optimizes buyer comments, saves, shares & sales)."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

BRAIN_PATH = Path(__file__).resolve().parent / "ad_brain.json"
DEFAULT_ANGLES = ("crash", "ghosted", "clock")
DEFAULT_STYLES = (
    "story_gif_arc",
    "native_raw",
    "fast_montage",
    "story_hook",
    "split_showcase",
    "meme_interrupt",
)
KASUGA_RETRO_STYLES = DEFAULT_STYLES + ("ps1_retro", "ps1_retro")


def load_ad_brain(path: Path = BRAIN_PATH) -> dict[str, Any]:
    if not path.exists():
        return {
            "angle_scores": {a: 1.0 for a in DEFAULT_ANGLES},
            "style_scores": {s: 1.0 for s in DEFAULT_STYLES},
            "used_scripts": [],
            "ads": [],
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("angle_scores", {a: 1.0 for a in DEFAULT_ANGLES})
            style_scores = data.setdefault("style_scores", {})
            for s in DEFAULT_STYLES:
                style_scores.setdefault(s, 1.0)
            data.setdefault("used_scripts", [])
            data.setdefault("ads", [])
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {
        "angle_scores": {a: 1.0 for a in DEFAULT_ANGLES},
        "style_scores": {s: 1.0 for s in DEFAULT_STYLES},
        "used_scripts": [],
        "ads": [],
    }


def save_ad_brain(data: dict[str, Any], path: Path = BRAIN_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data["ads"] = list(data.get("ads") or [])[-100:]
    data["used_scripts"] = list(data.get("used_scripts") or [])[-250:]
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def score_ad_performance(
    plays: int,
    comments: int,
    shares: int,
    saves: int,
    link_clicks: int = 0,
    sales: int = 0,
) -> float:
    """Score an ad by buying intent, penalizing empty views with zero comments/clicks."""
    views = max(1, plays)
    comment_rate = (comments / views) * 100.0
    intent_score = (
        sales * 25.0
        + link_clicks * 4.0
        + comments * 3.0
        + saves * 1.5
        + shares * 1.5
        + comment_rate * 2.0
    )
    if plays >= 1000 and comments == 0 and link_clicks == 0 and sales == 0:
        intent_score -= 1.5  # Views without buying interest are penalized
    return round(intent_score, 3)


def pick_winning_angle(
    brain: dict[str, Any],
    candidates: tuple[str, ...] = DEFAULT_ANGLES,
    rng: random.Random | None = None,
) -> str:
    """Exploit top-converting creative angle 80% of the time, explore 20%."""
    r = rng or random.Random()
    scores = dict(brain.get("angle_scores") or {})
    if r.random() < 0.20 or not scores:
        return r.choice(candidates)
    return max(candidates, key=lambda a: float(scores.get(a, 1.0)))


def pick_winning_style(
    brain: dict[str, Any],
    candidates: tuple[str, ...] = DEFAULT_STYLES,
    rng: random.Random | None = None,
) -> str:
    """Exploit top-converting visual editing style 65% of the time, explore 35% to keep evolving."""
    r = rng or random.Random()
    scores = dict(brain.get("style_scores") or {})
    if r.random() < 0.35 or not scores:
        return r.choice(candidates)
    return max(candidates, key=lambda s: float(scores.get(s, 1.0)))


def _norm_script(text: str) -> str:
    return " ".join("".join(ch for ch in (text or "").lower() if ch.isalnum() or ch.isspace()).split())


def is_script_duplicate(brain: dict[str, Any], script: str) -> bool:
    """Return True if script matches or heavily overlaps any previously cooked script."""
    norm = _norm_script(script)
    if not norm:
        return True
    used = [_norm_script(s) for s in (brain.get("used_scripts") or []) if _norm_script(s)]
    if norm in used:
        return True
    words = set(norm.split())
    if len(words) >= 6:
        for prev in used[-60:]:
            pwords = set(prev.split())
            if pwords and (len(words & pwords) / max(len(words), len(pwords))) >= 0.80:
                return True
    return False


def record_used_script(brain: dict[str, Any], script: str) -> None:
    """Persist script so it is never reused for another video."""
    used = list(brain.get("used_scripts") or [])
    if script and script not in used:
        used.append(script)
    brain["used_scripts"] = used[-250:]


def record_ad_outcome(
    brain: dict[str, Any],
    angle: str,
    plays: int,
    comments: int,
    shares: int,
    saves: int,
    link_clicks: int = 0,
    sales: int = 0,
    style: str = "",
) -> float:
    """Update creative angle and visual style scores using real conversion/intent metrics."""
    perf = score_ad_performance(plays, comments, shares, saves, link_clicks, sales)
    delta = 0.35 if perf > 2.0 else (-0.25 if perf <= 0.0 else 0.05)

    scores = dict(brain.get("angle_scores") or {})
    cur = float(scores.get(angle, 1.0))
    scores[angle] = round(max(0.2, min(10.0, cur + delta)), 3)
    brain["angle_scores"] = scores

    if style:
        style_scores = dict(brain.get("style_scores") or {})
        cur_s = float(style_scores.get(style, 1.0))
        style_scores[style] = round(max(0.2, min(10.0, cur_s + delta)), 3)
        brain["style_scores"] = style_scores
    return perf


def ingest_sales_records(brain: dict[str, Any], records: list[dict[str, Any]]) -> int:
    """Ingest attributed link_clicks and purchases per creative angle/style (from itch.io/UTM export)."""
    updated = 0
    for row in records:
        angle = str(row.get("angle") or "").strip()
        if not angle:
            continue
        record_ad_outcome(
            brain,
            angle=angle,
            plays=int(row.get("plays") or 0),
            comments=int(row.get("comments") or 0),
            shares=int(row.get("shares") or 0),
            saves=int(row.get("saves") or 0),
            link_clicks=int(row.get("link_clicks") or 0),
            sales=int(row.get("sales") or 0),
            style=str(row.get("style") or "").strip(),
        )
        updated += 1
    return updated
