"""Model-Agnostic Storytelling & Scene Engine (Playbook + Creative Memory + Visual/Audio Plan)."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from creative_memory import (  # noqa: E402
    check_semantic_novelty,
    load_memory,
    record_creative_entry,
    save_memory,
)
from model_router import ModelRouter, QuotaExhaustedError, classify_http_error  # noqa: E402

PRODUCTS_PATH = BASE_DIR / "products.json"
INTEL_PATH = BASE_DIR / "product_intelligence.json"
PROFILES_PATH = BASE_DIR / "account_profiles.json"
PLAYBOOK_PATH = BASE_DIR / "WRITING_PLAYBOOK.md"
STORY_DB_PATH = BASE_DIR / "story_db.json"
DEFAULT_CHECKPOINT_DIR = BASE_DIR / "checkpoints"

VALID_EMOTIONS = (
    "confusion",
    "frustration",
    "realization",
    "relief",
    "excitement",
    "suspense",
    "proud",
)

SCENE_METHODS = (
    "continuity_sequence",
    "parallax_25d",
    "ai_generated_visual",
    "ai_scene_frame",
    "skeletal_2d_character",
    "animated_character_2d",
    "sprite_animation_2d",
    "three_js_3d",
    "three_js_cinematic",
    "psx_horror_crt",
    "motion_vfx_editorial",
    "kinetic_editorial",
    "reaction_clip_mp4",
    "reaction_actor",
    "real_footage_showcase",
    "product_showcase",
)

BANNED_PHRASES_RE = re.compile(
    r"\b(ai|a\.i\.|artificial intelligence|sale|discount|limited time|hurry|pov|me when|"
    r"game[- ]changer|revolutionize|look no further|unlock your|elevate your|"
    r"we rigged|god-tier|act fast|don't miss out|level up your game|save your sanity|"
    r"i just need|so i dropped in)\b",
    re.I,
)

FALSE_ACHIEVEMENT_RE = re.compile(
    r"\b(begging for the steam link|went viral|blew up|skyrocketed|"
    r"everyone is talking about|thousands of wishlists|client was blown away|"
    r"made thousands|got hired from this)\b",
    re.I,
)

STORY_JARGON_RE = re.compile(
    r"\b(vertex weights?|weight[- ]?paint(?:ing)?|topology|mesh deformation|"
    r"armature|skinning|uvs?|uv unwrap|clean skeletons?|clipping|rigging)\b",
    re.I,
)


class GeminiQuotaError(QuotaExhaustedError):
    """Backward-compatible structured quota exception."""

    def __init__(self, status: int, quota_type: str, message: str, retry_delay_sec: float | None = None, details: Any = None):
        self.status = status
        self.details = details
        super().__init__("gemini", quota_type, message, retry_delay_sec=retry_delay_sec)


def parse_gemini_http_error(status: int, body_text: str) -> GeminiQuotaError:
    classified = classify_http_error("gemini", status, body_text)
    if isinstance(classified, QuotaExhaustedError):
        return GeminiQuotaError(status, classified.quota_type, classified.message, retry_delay_sec=classified.retry_delay_sec)
    return GeminiQuotaError(status, "UNKNOWN", str(classified))


def load_product_intelligence(path: Path = INTEL_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_account_profile(account_name: str, path: Path = PROFILES_PATH) -> dict[str, Any]:
    if not account_name or not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return dict((data.get("accounts") or {}).get(account_name) or {})


def load_playbook(path: Path = PLAYBOOK_PATH) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def load_story_db(path: Path = STORY_DB_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"stories": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("stories", [])
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"stories": []}


def save_story_db(db: dict[str, Any], path: Path = STORY_DB_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    db["stories"] = list(db.get("stories") or [])[-300:]
    path.write_text(json.dumps(db, indent=2) + "\n", encoding="utf-8")


def _tokens(text: str) -> set[str]:
    stop = {"the", "a", "an", "and", "or", "to", "of", "in", "on", "for", "is", "it", "you", "your", "i", "my"}
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2 and w not in stop}


def is_premise_duplicate(db: dict[str, Any], candidate: dict[str, Any]) -> tuple[bool, str]:
    """Compare core premise, protagonist, conflict, and hook against stored story memory."""
    recent = list(db.get("stories") or [])[-40:]
    c_prot = _tokens(str(candidate.get("protagonist") or ""))
    c_conf = _tokens(str(candidate.get("conflict") or ""))
    c_prem = _tokens(str(candidate.get("core_premise") or candidate.get("premise_summary") or ""))
    c_hook = _tokens(str(candidate.get("hook_line") or ""))

    for prev in recent:
        p_prem = _tokens(str(prev.get("core_premise") or prev.get("premise_summary") or ""))
        p_conf = _tokens(str(prev.get("conflict") or ""))
        p_hook = _tokens(str(prev.get("hook_line") or ""))
        p_prot = _tokens(str(prev.get("protagonist") or ""))
        if c_prem and p_prem and len(c_prem & p_prem) / max(len(c_prem), len(p_prem)) >= 0.50:
            return True, f"premise overlap with {prev.get('id')}"
        if c_hook and p_hook and len(c_hook & p_hook) / max(len(c_hook), len(p_hook)) >= 0.55:
            return True, f"hook overlap with {prev.get('id')}"
        if c_conf and p_conf and len(c_conf & p_conf) / max(len(c_conf), len(p_conf)) >= 0.55:
            return True, f"conflict overlap with {prev.get('id')}"
        if c_prot and p_prot and len(c_prot & p_prot) / max(len(c_prot), len(p_prot)) >= 0.70:
            return True, f"protagonist overlap with {prev.get('id')}"
    return False, ""


def select_distinct_premises(
    premises: list[dict[str, Any]],
    db: dict[str, Any],
    count: int = 3,
    memory: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Locally filter duplicates against both story_db and semantic creative_memory."""
    temp_db = {"stories": list(db.get("stories") or [])}
    temp_mem = {"entries": list((memory or {}).get("entries") or [])}
    selected: list[dict[str, Any]] = []
    for idx, p in enumerate(premises):
        dup, _ = is_premise_duplicate(temp_db, p)
        if dup:
            continue
        is_novel, _, _ = check_semantic_novelty(temp_mem, p)
        if not is_novel:
            continue
        selected.append(p)
        temp_db["stories"].append({
            "id": f"sel_{idx}",
            "core_premise": p.get("core_premise"),
            "protagonist": p.get("protagonist"),
            "conflict": p.get("conflict"),
        })
        temp_mem["entries"].append({
            "creative_id": f"sel_{idx}",
            "premise": p.get("core_premise"),
            "protagonist": p.get("protagonist"),
            "conflict": p.get("conflict"),
            "narrative_device": p.get("narrative_device", ""),
        })
        if len(selected) >= count:
            break
    return selected


def validate_storyboard(story: dict[str, Any], intel: dict[str, Any], db: dict[str, Any]) -> tuple[bool, list[str]]:
    """Deterministic local QC validator (0 LLM API calls)."""
    errors: list[str] = []
    cta_kw = str(intel.get("cta_keyword") or "").strip()
    beats = story.get("beats") or []
    if len(beats) < 4:
        errors.append(f"expected >=4 story beats, got {len(beats)}")
    hook_text = str((beats[0] if beats else {}).get("narration") or "")
    if re.search(r"\b(pack|bundle|download|comment|buy|grab|150\+|170\+|50\+|45\+|30\+)\b", hook_text, re.I):
        errors.append("hook starts with product-selling language")
    full_script = " ".join(str(b.get("narration") or "").strip() for b in beats).strip()
    if BANNED_PHRASES_RE.search(full_script):
        errors.append("contains banned AI/crutch/urgency phrase")
    if FALSE_ACHIEVEMENT_RE.search(full_script):
        errors.append("contains fabricated social proof or false achievement")
    if "$" in full_script:
        errors.append("contains dollar price")
    pre_reveal = " ".join(str(b.get("narration") or "").strip() for b in beats[:-2]).strip()
    if STORY_JARGON_RE.search(pre_reveal):
        errors.append("story beats contain technical 3D jargon")
    if cta_kw and cta_kw.lower() not in full_script.lower():
        errors.append(f"missing CTA keyword '{cta_kw}'")
    dup, reason = is_premise_duplicate(db, {
        "protagonist": story.get("protagonist"),
        "conflict": story.get("conflict"),
        "core_premise": story.get("core_premise"),
        "hook_line": hook_text,
    })
    if dup:
        errors.append(f"duplicate premise: {reason}")
    return len(errors) == 0, errors


def enrich_scene_blueprint(
    story: dict[str, Any],
    product_key: str,
    account_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Intelligent Visual Director: select diverse multi-method engines by story stage & account niche."""
    prof = account_profile or {}
    preferred_methods = list(prof.get("visual_identity") or ["parallax_25d", "three_js_3d", "sprite_animation_2d", "real_footage_showcase"])
    is_psx = product_key in {"props", "buildings_50", "buildings_45", "interior", "japanese", "su3yaki"} or "psx_horror_crt" in preferred_methods

    beats = list(story.get("beats") or [])
    method_by_stage = {
        "hook": "parallax_25d" if not is_psx else "three_js_3d",
        "story_development": "skeletal_2d_character" if not is_psx else "sprite_animation_2d",
        "conflict": "three_js_3d" if not is_psx else "reaction_clip_mp4",
        "desire": "motion_vfx_editorial" if not is_psx else "parallax_25d",
        "product_reveal": "real_footage_showcase",
        "cta": "real_footage_showcase",
    }
    vfx_by_stage = {
        "hook": "crt_horror" if is_psx else "speed_lines",
        "story_development": "clean",
        "conflict": "chromatic_glitch",
        "desire": "kinetic_mask",
        "product_reveal": "clean",
        "cta": "clean",
    }
    sfx_intent_by_stage = {
        "hook": "sub_hit",
        "story_development": "whoosh_clean",
        "conflict": "glitch_interrupt",
        "desire": "horror_riser" if is_psx else "tension_riser",
        "product_reveal": "modern_reveal_drop",
        "cta": "clean_pop_confirm",
    }
    camera_by_stage = {
        "hook": "snap_zoom_in",
        "story_development": "slow_push_pan",
        "conflict": "micro_shake_impact",
        "desire": "mask_wipe_reveal",
        "product_reveal": "orbital_dolly",
        "cta": "lock_center_emphasis",
    }
    scenes: list[dict[str, Any]] = []
    prev_method = ""
    fallback_cycle = ["parallax_25d", "three_js_3d", "sprite_animation_2d", "skeletal_2d_character", "motion_vfx_editorial"]
    for idx, b in enumerate(beats):
        stage = str(b.get("stage") or f"beat_{idx+1}")
        words = max(4, len(str(b.get("narration") or "").split()))
        dur_sec = float(b.get("duration_sec") or max(1.8, min(4.6, round(words / 2.7 + 0.5, 2))))
        chosen_method = (
            b.get("visual_method") if b.get("visual_method") in SCENE_METHODS
            else method_by_stage.get(stage, "motion_vfx_editorial")
        )
        # Prevent consecutive repetition of non-footage visual methods
        if chosen_method == prev_method and chosen_method not in {"product_showcase", "real_footage_showcase"}:
            chosen_method = fallback_cycle[(idx + 1) % len(fallback_cycle)]
        prev_method = chosen_method
        three_variant = str(
            b.get("three_variant")
            or ("psx_alley" if is_psx else ("glitch_clones" if "conflict" in stage else "prop_turntable"))
        )
        vfx_mode = str(b.get("vfx_mode") or vfx_by_stage.get(stage, "clean"))
        scenes.append({
            "scene_index": idx + 1,
            "stage": stage,
            "duration_sec": dur_sec,
            "narrative_purpose": b.get("narrative_purpose") or stage,
            "visual_method": chosen_method,
            "three_variant": three_variant,
            "vfx_mode": vfx_mode,
            "on_screen_text": b.get("on_screen_text") or "",
            "visual_concept": b.get("viewer_sees") or b.get("visual_concept") or story.get("core_premise", ""),
            "characters_and_objects": b.get("characters_and_objects") or story.get("protagonist", "indie dev"),
            "character_actions": b.get("character_actions") or b.get("reaction_gif_action") or "expressive reaction",
            "background_environment": b.get("background_environment") or story.get("setting", "studio desk"),
            "camera_direction": b.get("camera_composition") or camera_by_stage.get(stage, "slow_push_pan"),
            "composition": "9:16_ig_safe_zone",
            "animation_instructions": b.get("animation_instructions") or "gsap_frame_eased_motion",
            "typography": b.get("typography") or "bold_word_synced_highlights",
            "visual_effects": vfx_mode,
            "narration": str(b.get("narration") or "").strip(),
            "reaction_emotion": str(b.get("reaction_emotion") or "confusion").lower(),
            "product_footage_cue": b.get("product_footage_cue") or ("full_showcase" if stage in {"product_reveal", "cta"} else "None"),
            "transition": b.get("transition_to_next") or "whip_cut",
            "intended_emotional_reaction": str(b.get("reaction_emotion") or "curiosity").lower(),
            "audio_plan": {
                "music_direction": prof.get("sonic_direction") or story.get("sonic_identity") or "modern_lofi_phonk",
                "sfx_intent": b.get("sfx_intent") or sfx_intent_by_stage.get(stage, "whoosh_clean"),
                "duck_music_for_voice": stage != "cta",
            },
        })
    story["scenes"] = scenes
    story["estimated_duration_sec"] = round(sum(s["duration_sec"] for s in scenes), 2)
    return story


def batch_ideate_premises(
    intel: dict[str, Any],
    router: ModelRouter,
    db: dict[str, Any],
    account_profile: dict[str, Any] | None = None,
    batch_size: int = 6,
) -> list[dict[str, Any]]:
    motivations = "\n".join(f"- {m}" for m in (intel.get("buyer_motivations") or []))
    recent = "\n".join(
        f"- {s.get('core_premise')} (conflict={s.get('conflict')})"
        for s in (db.get("stories") or [])[-12:]
    )
    prof_hint = (
        f"Account Niche: {account_profile.get('niche')} | Audience: {account_profile.get('audience')}\n"
        if account_profile else ""
    )
    prompt = (
        f"BATCH STORY IDEATION — Generate {batch_size} COMPLETELY DIFFERENT short-form story premises.\n"
        f"Product (reveal late): {intel['name']}\n{prof_hint}"
        f"Buyer Motivations (pick 1 distinct motivation per premise):\n{motivations}\n"
        + (f"PAST CONCEPTS (DO NOT REPEAT):\n{recent}\n" if recent else "")
        + "\nExplore absurdist comedy, misunderstandings, rivalries, horror/suspense, client stories, twists, and transformations.\n"
        'Return JSON: {"premises": [{"core_premise": "...", "target_buyer": "...", "buyer_motivation": "...", '
        '"genre": "comedy|horror|absurdist|drama|satire", "format": "skit|mini_trailer|comparison|story", '
        '"protagonist": "...", "setting": "...", "conflict": "...", "escalation": "...", "reversal": "...", '
        '"payoff": "...", "narrative_device": "...", "technique": "...", "hook_mechanism": "..."}]}'
    )
    res = router.generate_json(prompt, capability="strategy", temperature=0.95, max_tokens=2000)
    return list(res.get("premises") or [])


def batch_write_storyboards(
    intel: dict[str, Any],
    premises: list[dict[str, Any]],
    playbook: str,
    router: ModelRouter,
) -> list[dict[str, Any]]:
    cta_kw = intel["cta_keyword"]
    caps = "; ".join(intel.get("verified_capabilities") or [])
    prompt = (
        f"BATCH SCRIPTWRITING & VISUAL DIRECTION — Write {len(premises)} ultra-tight 14-18 second storyboards (38-52 words TOTAL narration each, 4-5 snappy beats; last 2 beats showcase the product).\n"
        f"PLAYBOOK:\n{playbook[:1800]}\n\n"
        f"PRODUCT: {intel['name']} ({intel['formats']})\nCAPABILITIES: {caps}\n"
        f"SELECTED PREMISES:\n{json.dumps(premises, indent=2)}\n\n"
        "Natural spoken human dialogue ONLY. NO 3D jargon before reveal, NO fake social proof, NO banned crutches.\n"
        'Return JSON: {"storyboards": [{"core_premise": "...", "target_buyer": "...", "buyer_motivation": "...", '
        '"genre": "...", "format": "...", "protagonist": "...", "setting": "...", "conflict": "...", '
        '"narrative_device": "...", "visual_treatment": "...", "editing_style": "...", "sonic_identity": "...", '
        '"product_integration": "...", "ending": "...", "beats": ['
        '{"stage": "hook|story_development|conflict|desire|product_reveal|cta", "narration": "...", '
        '"reaction_emotion": "confusion|frustration|realization|relief|excitement|suspense|proud", '
        '"viewer_sees": "...", "character_actions": "...", "background_environment": "...", '
        '"reaction_gif_action": "...", "camera_composition": "...", "product_footage_cue": "...", "transition_to_next": "..."}]}]}\n'
        f"Each storyboard's final beat must end with Comment {cta_kw}."
    )
    res = router.generate_json(prompt, capability="script", temperature=0.85, max_tokens=5600)
    return list(res.get("storyboards") or [])


def batch_editorial_review(
    storyboards: list[dict[str, Any]],
    intel: dict[str, Any],
    router: ModelRouter,
) -> list[dict[str, Any]]:
    cta_kw = intel["cta_keyword"]
    prompt = (
        "BATCH CREATIVE EDITOR — Review all storyboards against the 8 Playbook questions.\n"
        f"Eliminate robotic dialogue, 3D jargon before reveal, or fake social proof. Keep Comment {cta_kw} at the end.\n"
        f"DRAFTS:\n{json.dumps(storyboards, indent=2)}\n"
        'Return JSON: {"storyboards": [...exact same schema with sharpened human dialogue and "editor_notes"...]}'
    )
    res = router.generate_json(prompt, capability="editorial", temperature=0.72, max_tokens=5600)
    return list(res.get("storyboards") or []) or storyboards


def run_batched_pipeline(
    product_key: str,
    count: int = 3,
    checkpoint_dir: Path = DEFAULT_CHECKPOINT_DIR,
    gemini_api_key: str = "",
    persist_db: bool = True,
    run_editorial: bool = True,
    account_name: str = "",
    caller=None,
) -> list[dict[str, Any]]:
    """Execute checkpointed batched story pipeline via ModelRouter with creative memory."""
    intel = load_product_intelligence()[product_key]
    acct_prof = load_account_profile(account_name)
    playbook = load_playbook()
    db = load_story_db()
    mem = load_memory()
    router = ModelRouter(gemini_keys=gemini_api_key or None)
    cdir = checkpoint_dir / product_key
    cdir.mkdir(parents=True, exist_ok=True)

    p1 = cdir / "stage1_premises.json"
    p2 = cdir / "stage2_selected.json"
    p3 = cdir / "stage3_drafts.json"
    p4 = cdir / "stage4_reviewed.json"

    if p1.exists():
        premises = json.loads(p1.read_text(encoding="utf-8"))
    else:
        premises = caller["ideate"](intel, gemini_api_key, db) if caller else batch_ideate_premises(intel, router, db, account_profile=acct_prof)
        p1.write_text(json.dumps(premises, indent=2), encoding="utf-8")

    if p2.exists():
        selected = json.loads(p2.read_text(encoding="utf-8"))
    else:
        selected = select_distinct_premises(premises, db, count=count, memory=mem)
        p2.write_text(json.dumps(selected, indent=2), encoding="utf-8")
    if len(selected) < count:
        raise RuntimeError(f"Only {len(selected)}/{count} distinct premises passed semantic + DB dedup.")

    if p3.exists():
        drafts = json.loads(p3.read_text(encoding="utf-8"))
    else:
        drafts = caller["write"](intel, selected, playbook, gemini_api_key) if caller else batch_write_storyboards(intel, selected, playbook, router)
        p3.write_text(json.dumps(drafts, indent=2), encoding="utf-8")

    if p4.exists():
        reviewed = json.loads(p4.read_text(encoding="utf-8"))
    else:
        needs_edit = any(not validate_storyboard(d, intel, db)[0] for d in drafts)
        if run_editorial or needs_edit:
            reviewed = caller["edit"](drafts, intel, gemini_api_key) if caller else batch_editorial_review(drafts, intel, router)
        else:
            reviewed = drafts
        p4.write_text(json.dumps(reviewed, indent=2), encoding="utf-8")

    approved: list[dict[str, Any]] = []
    temp_db = {"stories": list(db.get("stories") or [])}
    for i, st in enumerate(reviewed[:count]):
        ok, errs = validate_storyboard(st, intel, temp_db)
        if not ok:
            raise RuntimeError(f"Storyboard {i+1} failed local QC: {errs}")
        st["id"] = st.get("id") or f"{product_key}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{i+1}"
        st["product"] = product_key
        st["account"] = account_name
        st["cta_keyword"] = intel["cta_keyword"]
        st["full_script"] = " ".join(str(b.get("narration") or "").strip() for b in st.get("beats") or []).strip()
        enrich_scene_blueprint(st, product_key, account_profile=acct_prof)
        approved.append(st)
        temp_db["stories"].append({
            "id": st["id"],
            "product": product_key,
            "core_premise": st.get("core_premise"),
            "protagonist": st.get("protagonist"),
            "conflict": st.get("conflict"),
            "hook_line": (st.get("beats") or [{}])[0].get("narration"),
            "full_script": st["full_script"],
        })
        record_creative_entry(mem, st)

    if persist_db:
        save_story_db(temp_db)
        save_memory(mem)
    return approved


def main() -> int:
    parser = argparse.ArgumentParser(description="Model-Agnostic Storytelling & Scene Engine.")
    parser.add_argument("--product", default="anime")
    parser.add_argument("--account", default="")
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--checkpoint-dir", default=str(DEFAULT_CHECKPOINT_DIR))
    parser.add_argument("--out", default="")
    parser.add_argument("--no-persist", action="store_true")
    parser.add_argument("--skip-editorial", action="store_true")
    args = parser.parse_args()

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    try:
        stories = run_batched_pipeline(
            args.product,
            count=args.count,
            checkpoint_dir=Path(args.checkpoint_dir),
            gemini_api_key=gemini_key,
            persist_db=not args.no_persist,
            run_editorial=not args.skip_editorial,
            account_name=args.account,
        )
    except QuotaExhaustedError as qerr:
        print(f"QUOTA_ERROR: type={qerr.quota_type} provider={qerr.provider} retry_delay={qerr.retry_delay_sec}s message={qerr.message}")
        return 2
    if args.out:
        Path(args.out).write_text(json.dumps(stories, indent=2), encoding="utf-8")
    for idx, s in enumerate(stories, 1):
        print(f"Approved {idx}/{len(stories)}: {s['id']} ({s.get('estimated_duration_sec')}s) | {s.get('core_premise')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
