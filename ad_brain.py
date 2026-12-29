"""Sales-driven Creative Brain for Ad Studio (optimizes buyer comments, saves, shares & sales)."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

BRAIN_PATH = Path(__file__).resolve().parent / "ad_brain.json"
DEFAULT_ANGLES = ("crash", "ghosted", "clock")


def load_ad_brain(path: Path = BRAIN_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"angle_scores": {a: 1.0 for a in DEFAULT_ANGLES}, "ads": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("angle_scores", {a: 1.0 for a in DEFAULT_ANGLES})
            data.setdefault("ads", [])
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"angle_scores": {a: 1.0 for a in DEFAULT_ANGLES}, "ads": []}


def save_ad_brain(data: dict[str, Any], path: Path = BRAIN_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data["ads"] = list(data.get("ads") or [])[-100:]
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


def record_ad_outcome(
    brain: dict[str, Any],
    angle: str,
    plays: int,
    comments: int,
    shares: int,
    saves: int,
    link_clicks: int = 0,
    sales: int = 0,
) -> float:
    """Update creative angle score using real conversion/intent metrics."""
    perf = score_ad_performance(plays, comments, shares, saves, link_clicks, sales)
    scores = dict(brain.get("angle_scores") or {})
    cur = float(scores.get(angle, 1.0))
    delta = 0.35 if perf > 2.0 else (-0.25 if perf <= 0.0 else 0.05)
    scores[angle] = round(max(0.2, min(10.0, cur + delta)), 3)
    brain["angle_scores"] = scores
    return perf


def ingest_sales_records(brain: dict[str, Any], records: list[dict[str, Any]]) -> int:
    """Ingest attributed link_clicks and purchases per creative angle (from itch.io/UTM export)."""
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
        )
        updated += 1
    return updated
