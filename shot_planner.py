"""Continuity-Aware Shot Planner: Decomposes Narrative Events into Covered Camera Shots + Continuity Record."""

from __future__ import annotations

import re
from typing import Any

SHOT_TYPES = (
    "establishing_shot",
    "wide_shot",
    "medium_shot",
    "close_up",
    "object_insert",
    "pov_shot",
    "reaction_shot",
    "reverse_angle",
    "action_shot",
    "environmental_shot",
    "transition_shot",
)

STOP_KWS = {"the", "and", "was", "down", "with", "that", "this", "beside", "along", "into", "when", "then", "saw", "there"}


def build_scene_continuity_record(
    narration: str,
    setting: str = "",
    protagonist: str = "",
    visual_tone: str = "natural_daylight",
) -> dict[str, Any]:
    """Construct the shared Continuity Record governing environment, light, subjects, and movement."""
    low = f"{narration} {setting}".lower()
    indoor_hits = any(w in low for w in ("room", "office", "desk", "kitchen", "bedroom", "indoor", "hallway", "shop", "house", "monitor", "coffee"))
    location_type = "indoor" if indoor_hits else "outdoor"
    is_night = any(w in low for w in ("night", "midnight", "4 am", "3 am", "2 am", "dark", "neon"))
    time_of_day = "night" if is_night else "day"
    if "street" in low or "sidewalk" in low or "curb" in low:
        env_name = "street"
    elif "park" in low or "bench" in low or "grass" in low:
        env_name = "park"
    elif "office" in low or "desk" in low:
        env_name = "office"
    elif "bedroom" in low:
        env_name = "bedroom"
    else:
        env_name = "street" if location_type == "outdoor" else "office"

    subjects: list[str] = []
    for cand in ("man", "woman", "person", "developer", "boy", "girl", "duck", "dog", "cat", "bird"):
        if cand in low:
            subjects.append(cand)
    if not subjects and protagonist:
        subjects.append(protagonist.split(",")[0].strip().lower())

    objects: list[str] = [o for o in ("duck", "bench", "coffee", "mug", "monitor", "keyboard", "phone", "car", "door") if o in low]

    return {
        "environment": {
            "location_type": location_type,
            "environment_name": env_name,
            "weather": "rainy" if "rain" in low else "clear",
            "time_of_day": time_of_day,
            "background_elements": ["sidewalk", "trees", "curb"] if env_name == "street" else ["monitor", "desk"],
        },
        "visual_appearance": {
            "lighting": "dark_moody" if is_night else "neutral",
            "palette": "cool_neon" if is_night else "natural_balanced",
            "contrast": 0.48 if is_night else 0.42,
            "target_brightness": 0.28 if is_night else 0.54,
            "atmosphere": visual_tone,
        },
        "subjects": {
            "protagonist": subjects[0] if subjects else "person",
            "all_subjects": subjects or ["person"],
            "objects": objects,
        },
        "movement": {
            "expected_screen_direction": "left_to_right",
            "allow_hflip_for_direction": True,
        },
        "narrative_state": {
            "summary": narration.strip(),
            "before": "Establishing environment before incident",
            "during": narration.strip(),
            "after": "Resolution or transition into product proof",
        },
    }


def _clean_terms(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if len(w) >= 3 and w not in STOP_KWS]


def plan_continuity_shots(
    narration: str,
    continuity_record: dict[str, Any] | None = None,
    target_duration_sec: float = 10.0,
    explicit_shots: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Break a single narrative beat/story into 3-8 continuity-linked camera shots + search queries."""
    record = continuity_record or build_scene_continuity_record(narration)
    env = record["environment"]
    subj = record["subjects"]
    loc_word = env["environment_name"]
    lead = subj["protagonist"]
    secondary_obj = next((o for o in subj["objects"] if o != lead), (subj["all_subjects"][1] if len(subj["all_subjects"]) > 1 else ""))

    planned_specs: list[dict[str, Any]] = []
    if explicit_shots:
        raw_shots = explicit_shots
    elif secondary_obj:
        # Classic 4-to-5 shot continuity encounter pattern (e.g., Walking -> Object -> Notice/Reaction -> Object Action -> Resolution)
        raw_shots = [
            {
                "shot_type": "establishing_shot",
                "shot_scale": "wide",
                "subject": lead,
                "action": "walking" if env["location_type"] == "outdoor" else "working",
                "narrative_role": f"Establish {lead} moving in {loc_word}",
                "queries": [
                    f"{lead} walking {loc_word}" if env["location_type"] == "outdoor" else f"{lead} sitting {loc_word}",
                    f"person walking sidewalk {loc_word}" if env["location_type"] == "outdoor" else f"person working desk {loc_word}",
                ],
                "expected_direction": "left_to_right",
            },
            {
                "shot_type": "object_insert",
                "shot_scale": "close_up",
                "subject": secondary_obj,
                "action": "sitting" if secondary_obj == "duck" else "idle",
                "narrative_role": f"Reveal {secondary_obj} encountered in the same {loc_word}",
                "queries": [f"{secondary_obj} {loc_word}", f"{secondary_obj} closeup", secondary_obj],
                "expected_direction": "static",
            },
            {
                "shot_type": "reaction_shot",
                "shot_scale": "medium",
                "subject": lead,
                "action": "looking surprised",
                "narrative_role": f"{lead} notices {secondary_obj} and reacts",
                "queries": [f"{lead} looking down surprised", f"person looking surprised {loc_word}", "person looking down"],
                "expected_direction": "left_to_right",
            },
            {
                "shot_type": "action_shot",
                "shot_scale": "medium",
                "subject": secondary_obj,
                "action": "moving",
                "narrative_role": f"{secondary_obj} reacts or moves in continuation",
                "queries": [f"{secondary_obj} walking moving", f"{secondary_obj} park street", secondary_obj],
                "expected_direction": "left_to_right",
            },
            {
                "shot_type": "wide_shot",
                "shot_scale": "wide",
                "subject": lead,
                "action": "continuing",
                "narrative_role": "Scene resolution / walk away",
                "queries": [f"{lead} walking away {loc_word}", f"{loc_word} {env['time_of_day']}"],
                "expected_direction": "left_to_right",
            },
        ]
    else:
        terms = " ".join(_clean_terms(narration)[:4]) or loc_word
        raw_shots = [
            {
                "shot_type": "establishing_shot",
                "shot_scale": "wide",
                "subject": lead,
                "action": "establishing",
                "narrative_role": f"Establish {loc_word} setting",
                "queries": [f"{loc_word} {env['time_of_day']}", terms],
                "expected_direction": "left_to_right",
            },
            {
                "shot_type": "medium_shot",
                "shot_scale": "medium",
                "subject": lead,
                "action": "acting",
                "narrative_role": "Subject action in frame",
                "queries": [f"{lead} {loc_word}", terms],
                "expected_direction": "left_to_right",
            },
            {
                "shot_type": "reaction_shot",
                "shot_scale": "close_up",
                "subject": lead,
                "action": "reacting",
                "narrative_role": "Subject facial / kinetic reaction",
                "queries": [f"{lead} reaction closeup", f"{lead} looking"],
                "expected_direction": "static",
            },
        ]

    n_shots = max(1, len(raw_shots))
    per_shot_sec = round(max(1.2, min(3.0, target_duration_sec / n_shots)), 2)
    for idx, sh in enumerate(raw_shots):
        planned_specs.append({
            "shot_index": idx + 1,
            "shot_type": sh.get("shot_type") if sh.get("shot_type") in SHOT_TYPES else "medium_shot",
            "shot_scale": sh.get("shot_scale") or "medium",
            "subject": sh.get("subject") or lead,
            "action": sh.get("action") or "",
            "narrative_role": sh.get("narrative_role") or "",
            "queries": list(sh.get("queries") or [narration[:50]]),
            "expected_direction": sh.get("expected_direction") or "left_to_right",
            "duration_sec": float(sh.get("duration_sec") or per_shot_sec),
            "location_type": env["location_type"],
            "environment_name": env["environment_name"],
            "time_of_day": env["time_of_day"],
        })

    return {
        "continuity_record": record,
        "shots": planned_specs,
    }
