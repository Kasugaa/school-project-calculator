"""Permanent Creative Memory & Semantic Deduplication for Ad Studio."""

from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MEMORY_PATH = Path(__file__).resolve().parent / "creative_memory.json"

STOPWORDS = {
    "the", "a", "an", "and", "or", "to", "of", "in", "on", "for", "is", "it",
    "you", "your", "i", "my", "he", "she", "they", "we", "this", "that", "with",
}


def load_memory(path: Path = MEMORY_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": 2, "entries": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("schema_version", 2)
            data.setdefault("entries", [])
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"schema_version": 2, "entries": []}


def save_memory(mem: dict[str, Any], path: Path = MEMORY_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mem["entries"] = list(mem.get("entries") or [])[-500:]
    path.write_text(json.dumps(mem, indent=2) + "\n", encoding="utf-8")


def _tf_vector(text: str) -> dict[str, float]:
    words = [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2 and w not in STOPWORDS]
    vec: dict[str, float] = {}
    for w in words:
        vec[w] = vec.get(w, 0.0) + 1.0
    for i in range(len(words) - 1):
        bg = f"{words[i]}_{words[i+1]}"
        vec[bg] = vec.get(bg, 0.0) + 1.4
    return vec


def cosine_similarity(text_a: str, text_b: str) -> float:
    va = _tf_vector(text_a)
    vb = _tf_vector(text_b)
    if not va or not vb:
        return 0.0
    dot = sum(val * vb.get(k, 0.0) for k, val in va.items())
    na = math.sqrt(sum(v * v for v in va.values()))
    nb = math.sqrt(sum(v * v for v in vb.values()))
    return round(dot / max(na * nb, 1e-9), 4)


def check_semantic_novelty(
    mem: dict[str, Any],
    candidate: dict[str, Any],
    threshold: float = 0.42,
) -> tuple[bool, str, float]:
    """Return (is_novel, conflict_reason, max_similarity) against prior creative concepts."""
    entries = list(mem.get("entries") or [])[-60:]
    cand_premise = str(candidate.get("premise") or candidate.get("core_premise") or "")
    cand_hook = str(candidate.get("hook") or candidate.get("hook_line") or "")
    cand_conflict = str(candidate.get("conflict") or "")
    cand_sig = f"{cand_premise} {cand_conflict} {candidate.get('protagonist', '')} {candidate.get('narrative_device', '')}"

    max_sim = 0.0
    for prev in entries:
        prev_sig = (
            f"{prev.get('premise', '')} {prev.get('conflict', '')} "
            f"{prev.get('protagonist', '')} {prev.get('narrative_device', '')}"
        )
        sim_sig = cosine_similarity(cand_sig, prev_sig)
        sim_hook = cosine_similarity(cand_hook, str(prev.get("hook", "")))
        score = max(sim_sig, sim_hook)
        max_sim = max(max_sim, score)
        if sim_sig >= threshold:
            return False, f"semantic premise overlap ({sim_sig:.2f}) with {prev.get('creative_id')}", max_sim
        if sim_hook >= 0.50:
            return False, f"hook similarity ({sim_hook:.2f}) with {prev.get('creative_id')}", max_sim
    return True, "", max_sim


def record_creative_entry(mem: dict[str, Any], entry: dict[str, Any]) -> None:
    """Persist rich creative metadata + strategy + visual/sonic plan + eventual performance."""
    stored = {
        "creative_id": entry.get("creative_id") or entry.get("id") or f"cr_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "account": entry.get("account", ""),
        "product": entry.get("product", ""),
        "audience": entry.get("target_buyer") or entry.get("audience", ""),
        "buyer_motivation": entry.get("buyer_motivation", ""),
        "premise": entry.get("core_premise") or entry.get("premise", ""),
        "protagonist": entry.get("protagonist", ""),
        "setting": entry.get("setting", ""),
        "conflict": entry.get("conflict", ""),
        "hook": entry.get("hook_line") or ((entry.get("beats") or [{}])[0]).get("narration", ""),
        "genre": entry.get("genre", "comedy"),
        "format": entry.get("format", "skit"),
        "narrative_device": entry.get("narrative_device", ""),
        "visual_treatment": entry.get("visual_treatment", ""),
        "editing_style": entry.get("editing_style", ""),
        "sonic_identity": entry.get("sonic_identity", ""),
        "cta": entry.get("cta_keyword", ""),
        "full_script": entry.get("full_script", ""),
        "performance": entry.get("performance") or {"views": 0, "avg_watch_ms": 0, "shares": 0, "saved": 0, "dms": 0, "clicks": 0, "purchases": 0, "revenue": 0.0},
    }
    entries = [e for e in (mem.get("entries") or []) if e.get("creative_id") != stored["creative_id"]]
    entries.append(stored)
    mem["entries"] = entries[-500:]
