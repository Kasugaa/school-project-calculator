"""Explainable Sequence-Level Continuity Matching Engine."""

from __future__ import annotations

import re
from typing import Any


def score_shot_candidate(
    shot_spec: dict[str, Any],
    candidate: dict[str, Any],
    continuity_record: dict[str, Any],
    prev_selected: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Score one candidate clip against a shot spec, the scene Continuity Record, and neighboring cuts."""
    reasons: list[str] = []
    warnings: list[str] = []

    # Hard commercial rights gate
    if not candidate.get("commercial_permission"):
        return {"total": 0.0, "eligible": False, "reasons": ["rejected:commercial_permission_false"], "warnings": []}

    # 1. Narrative Compatibility (0..35)
    subj = str(shot_spec.get("subject") or "").lower()
    action = str(shot_spec.get("action") or "").lower()
    hay = " ".join([
        str(candidate.get("visual_description") or ""),
        " ".join(candidate.get("subjects") or []),
        " ".join(candidate.get("actions") or []),
        " ".join(candidate.get("objects") or []),
        " ".join(candidate.get("tags") or []),
        str(candidate.get("category") or ""),
        str(candidate.get("filename") or ""),
    ]).lower()
    narr_score = 0.0
    if subj and subj in hay:
        narr_score += 22.0
        reasons.append(f"subject '{subj}' matched")
    elif any(tok in hay for tok in re.findall(r"[a-z]+", subj) if len(tok) >= 3):
        narr_score += 14.0
    else:
        warnings.append(f"missing_subject:{subj}")

    act_tokens = [tok for tok in re.findall(r"[a-z]+", action) if len(tok) >= 3]
    if any(tok in hay for tok in act_tokens):
        narr_score += 13.0
        reasons.append(f"action '{action}' matched")
    elif act_tokens:
        narr_score += 4.0

    # 2. Environmental Compatibility (0..25) — indoor vs outdoor mismatch is heavily penalized
    rec_env = continuity_record.get("environment") or {}
    target_loc = str(rec_env.get("location_type") or "")
    target_env_name = str(rec_env.get("environment_name") or "")
    cand_loc = str(candidate.get("location_type") or "")
    cand_env = str(candidate.get("environment") or "").lower()
    cand_time = str(candidate.get("time_of_day") or "unknown")
    target_time = str(rec_env.get("time_of_day") or "day")

    env_score = 15.0
    if cand_loc and target_loc:
        if cand_loc == target_loc:
            env_score += 6.0
        else:
            env_score -= 14.0
            warnings.append(f"location_mismatch:{cand_loc}!={target_loc}")
    if target_env_name and target_env_name in (cand_env + " " + hay):
        env_score += 4.0
    if cand_time != "unknown" and cand_time != target_time:
        env_score -= 6.0
        warnings.append(f"time_of_day_mismatch:{cand_time}!={target_time}")
    env_score = max(0.0, min(25.0, env_score))

    # 3. Visual Compatibility (0..20): exposure/contrast delta vs scene target & previous shot
    vis_rec = continuity_record.get("visual_appearance") or {}
    target_bright = float((prev_selected or {}).get("brightness") or vis_rec.get("target_brightness") or 0.5)
    cand_bright = float(candidate.get("brightness") or 0.5)
    bright_diff = abs(cand_bright - target_bright)
    vis_score = max(0.0, 20.0 - bright_diff * 35.0)
    if bright_diff > 0.28:
        warnings.append(f"brightness_jump:{bright_diff:.2f}")

    # 4. Movement & Screen Direction Compatibility (0..10) + automatic hflip plan
    exp_dir = str(shot_spec.get("expected_direction") or "static")
    cand_dir = str(candidate.get("screen_direction") or "static")
    needs_hflip = False
    mov_score = 8.0
    if exp_dir in {"left_to_right", "right_to_left"} and cand_dir in {"left_to_right", "right_to_left"}:
        if cand_dir == exp_dir:
            mov_score = 10.0
            reasons.append(f"direction aligned ({cand_dir})")
        elif (continuity_record.get("movement") or {}).get("allow_hflip_for_direction", True):
            mov_score = 7.5
            needs_hflip = True
            reasons.append(f"hflip scheduled ({cand_dir} -> {exp_dir})")
        else:
            mov_score = 3.0
            warnings.append(f"direction_conflict:{cand_dir}")

    # 5. Editing & Duration Compatibility (0..10)
    usable_dur = float(candidate.get("usable_end_sec") or candidate.get("duration") or 0.0) - float(candidate.get("usable_start_sec") or 0.0)
    req_dur = float(shot_spec.get("duration_sec") or 1.8)
    if usable_dur <= 0:
        edit_score = 5.0
    elif usable_dur >= req_dur:
        edit_score = 10.0
    elif usable_dur >= req_dur * 0.6:
        edit_score = 6.5
    else:
        edit_score = 2.5
        warnings.append(f"clip_short:{usable_dur:.1f}s<{req_dur:.1f}s")

    total = round(narr_score + env_score + vis_score + mov_score + edit_score, 2)
    bright_adj = round(max(-0.18, min(0.18, (target_bright - cand_bright) * 0.6)), 3)
    return {
        "asset_id": candidate.get("asset_id"),
        "total": total,
        "eligible": total >= 50.0 and narr_score >= 14.0,
        "breakdown": {
            "narrative": round(narr_score, 1),
            "environment": round(env_score, 1),
            "visual": round(vis_score, 1),
            "movement": round(mov_score, 1),
            "editing": round(edit_score, 1),
        },
        "transforms": {
            "trim_start": float(candidate.get("usable_start_sec") or 0.0),
            "trim_duration": min(req_dur, max(0.8, usable_dur)) if usable_dur > 0 else req_dur,
            "hflip": needs_hflip,
            "brightness_adj": bright_adj,
            "contrast_adj": 1.06 if float(candidate.get("contrast") or 0.5) < 0.35 else 1.0,
        },
        "reasons": reasons,
        "warnings": warnings,
    }


def match_continuity_sequence(
    shot_plan: dict[str, Any],
    candidate_pool: list[dict[str, Any]],
    min_shot_score: float = 52.0,
) -> dict[str, Any]:
    """Select an optimal sequence of clips across shots while checking group-level continuity."""
    rec = shot_plan["continuity_record"]
    shots = list(shot_plan.get("shots") or [])
    used_ids: set[str] = set()
    prev_cand: dict[str, Any] | None = None
    selected_sequence: list[dict[str, Any]] = []
    missing_coverage: list[dict[str, Any]] = []
    attributions: list[str] = []

    for shot in shots:
        scored_pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for cand in candidate_pool:
            aid = str(cand.get("asset_id") or "")
            if aid in used_ids and len(candidate_pool) > len(shots):
                continue
            ev = score_shot_candidate(shot, cand, rec, prev_selected=prev_cand)
            scored_pairs.append((ev, cand))
        scored_pairs.sort(key=lambda pair: pair[0]["total"], reverse=True)

        best_ev, best_cand = scored_pairs[0] if scored_pairs else ({"total": 0.0, "eligible": False, "warnings": ["no_candidates"]}, None)
        if best_cand and best_ev["total"] >= min_shot_score and best_ev.get("eligible"):
            aid = str(best_cand.get("asset_id") or "")
            if aid:
                used_ids.add(aid)
            prev_cand = best_cand
            if best_cand.get("attribution_required") and best_cand.get("attribution_text"):
                txt = str(best_cand["attribution_text"])
                if txt not in attributions:
                    attributions.append(txt)
            selected_sequence.append({
                "shot": shot,
                "asset": best_cand,
                "evaluation": best_ev,
                "coverage_status": "matched_footage",
            })
        else:
            missing_coverage.append({
                "shot_index": shot["shot_index"],
                "shot_type": shot["shot_type"],
                "subject": shot["subject"],
                "action": shot["action"],
                "best_score": best_ev.get("total", 0.0),
                "reason": "; ".join(best_ev.get("warnings") or ["insufficient_continuity_match"]),
            })
            selected_sequence.append({
                "shot": shot,
                "asset": None,
                "evaluation": best_ev,
                "coverage_status": "fallback_generated_or_insert",
            })

    matched_scores = [s["evaluation"]["total"] for s in selected_sequence if s["coverage_status"] == "matched_footage"]
    seq_score = round(sum(matched_scores) / max(1, len(shots)), 2) if matched_scores else 0.0
    coverage_ratio = round(len(matched_scores) / max(1, len(shots)), 2)

    return {
        "continuity_score": seq_score,
        "coverage_ratio": coverage_ratio,
        "passed": coverage_ratio >= 0.6 and seq_score >= min_shot_score,
        "sequence": selected_sequence,
        "missing_coverage": missing_coverage,
        "attributions": attributions,
    }
