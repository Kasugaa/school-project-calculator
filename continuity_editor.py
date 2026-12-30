"""Continuity Editor & 10-Step Scene Search-to-Cut Orchestrator."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from continuity_matcher import match_continuity_sequence
from footage_analyzer import analyze_video_local
from footage_library import (
    COVERAGE_CATEGORIES,
    INDEX_PATH,
    FOOTAGE_DIR,
    load_footage_index,
    register_footage_asset,
    save_footage_index,
    search_footage_library,
)
from footage_sources import download_selected_clip, search_footage_cached
from model_router import ModelRouter
from shot_planner import build_scene_continuity_record, plan_continuity_shots

BASE_DIR = Path(__file__).resolve().parent


def render_edited_shot_mp4(
    src_path: Path,
    out_mp4: Path,
    trim_start: float = 0.0,
    duration_sec: float = 2.0,
    hflip: bool = False,
    brightness_adj: float = 0.0,
    contrast_adj: float = 1.0,
) -> Path | None:
    """Trim clip to action window, normalize exposure/direction, and render clean 1080x1920 30fps MP4."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not src_path.exists():
        return None
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    dur = max(0.8, duration_sec)
    is_img = src_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".svg"}

    ops: list[str] = []
    if hflip:
        ops.append("hflip")
    if abs(brightness_adj) > 0.01 or abs(contrast_adj - 1.0) > 0.01:
        ops.append(f"eq=brightness={brightness_adj:.3f}:contrast={contrast_adj:.3f}")
    pre = (",".join(ops) + ",") if ops else ""

    vf = (
        f"{pre}split[bg][fg];"
        "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4,eq=brightness=-0.22[bgf];"
        "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[fgf];"
        "[bgf][fgf]overlay=(W-w)/2:(H-h)/2,fps=30,format=yuv420p"
    )
    cmd = [ffmpeg, "-y"]
    if is_img:
        cmd += ["-loop", "1", "-t", f"{dur:.2f}", "-i", str(src_path)]
    else:
        cmd += ["-ss", f"{max(0.0, trim_start):.2f}", "-t", f"{dur:.2f}", "-i", str(src_path)]
    cmd += [
        "-vf", vf,
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90, check=False)
    if proc.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 1024:
        return out_mp4
    return None


def prepare_continuity_shots(
    match_report: dict[str, Any],
    work_dir: Path,
    allow_network_fallback: bool = True,
) -> list[dict[str, Any]]:
    """Produce continuity-normalized shot MP4 segments ready for Remotion/FFmpeg assembly."""
    work_dir.mkdir(parents=True, exist_ok=True)
    edited: list[dict[str, Any]] = []
    router: ModelRouter | None = None

    for idx, item in enumerate(match_report.get("sequence") or []):
        shot = item["shot"]
        asset = item.get("asset")
        ev = item.get("evaluation") or {}
        tf = ev.get("transforms") or {}
        shot_dur = float(shot.get("duration_sec") or 2.0)
        out_clip = work_dir / f"cont_shot_{idx+1:02d}.mp4"

        if asset and Path(str(asset.get("file_path") or "")).exists():
            src_p = Path(str(asset["file_path"]))
            res = render_edited_shot_mp4(
                src_p,
                out_clip,
                trim_start=float(tf.get("trim_start") or 0.0),
                duration_sec=shot_dur,
                hflip=bool(tf.get("hflip", False)),
                brightness_adj=float(tf.get("brightness_adj") or 0.0),
                contrast_adj=float(tf.get("contrast_adj") or 1.0),
            )
            if res:
                edited.append({
                    "shot_index": shot["shot_index"],
                    "shot_type": shot["shot_type"],
                    "duration_sec": shot_dur,
                    "clip_path": res,
                    "source": asset.get("source"),
                    "license": asset.get("license"),
                    "attribution_text": asset.get("attribution_text") or "",
                    "hflip_applied": bool(tf.get("hflip", False)),
                    "brightness_adj": float(tf.get("brightness_adj") or 0.0),
                    "continuity_score": ev.get("total", 0.0),
                    "coverage_status": "matched_footage",
                })
                continue

        # Coverage missing or incompatible -> generate clean $0 insert visual (never silent random stock!)
        if router is None:
            router = ModelRouter()
        desc = f"{shot.get('subject', '')} {shot.get('action', '')} in {shot.get('environment_name', 'scene')}".strip()
        gen_p, gen_src = router.generate_image(
            f"Cinematic {shot.get('shot_scale', 'medium')} shot, {desc}",
            work_dir / f"fallback_shot_{idx+1:02d}.jpg",
            width=720,
            height=1280,
            seed=200 + idx * 13,
            allow_network=allow_network_fallback,
        )
        res = None
        if gen_p.suffix.lower() in {".jpg", ".png", ".webp"}:
            res = render_edited_shot_mp4(gen_p, out_clip, duration_sec=shot_dur)
        edited.append({
            "shot_index": shot["shot_index"],
            "shot_type": shot["shot_type"],
            "duration_sec": shot_dur,
            "clip_path": res or gen_p,
            "source": gen_src,
            "license": "generated_fallback",
            "attribution_text": "",
            "hflip_applied": False,
            "brightness_adj": 0.0,
            "continuity_score": ev.get("total", 0.0),
            "coverage_status": "fallback_generated_insert",
        })
    return edited


def run_automated_scene_workflow(
    narration: str,
    work_dir: Path,
    setting: str = "",
    protagonist: str = "",
    target_duration_sec: float = 10.0,
    explicit_shots: list[dict[str, Any]] | None = None,
    index_path: Path = INDEX_PATH,
    footage_dir: Path = FOOTAGE_DIR,
    allow_network: bool = True,
) -> dict[str, Any]:
    """Run full 10-step continuity workflow: Plan -> Local Library -> Permitted APIs -> Analyze -> Match -> Edit."""
    rec = build_scene_continuity_record(narration, setting=setting, protagonist=protagonist)
    plan = plan_continuity_shots(narration, continuity_record=rec, target_duration_sec=target_duration_sec, explicit_shots=explicit_shots)
    index = load_footage_index(index_path)

    candidate_pool: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    # Search existing central library first ($0, 0 external API calls!)
    for shot in plan["shots"]:
        q_str = f"{shot['subject']} {shot['action']} {shot['environment_name']}"
        local_hits = search_footage_library(index, query=q_str, commercial_only=True)
        for lh in local_hits:
            aid = str(lh.get("asset_id") or "")
            if aid and aid not in seen_ids and Path(str(lh.get("file_path") or "")).exists():
                seen_ids.add(aid)
                candidate_pool.append(lh)

        # If local coverage is thin for this shot and network is permitted, query cached permitted sources
        if len(local_hits) < 1 and allow_network:
            queries_to_try = list(dict.fromkeys([*(shot.get("queries") or [])[:2], str(shot.get("subject") or "")]))
            for q in queries_to_try:
                if not q:
                    continue
                remote_hits = search_footage_cached(q, limit_per_source=3, allow_network=True)
                for cand in remote_hits[:2]:
                    cat = "animals" if shot["subject"] in {"duck", "dog", "cat", "bird"} else (
                        "street_scenes" if rec["environment"]["environment_name"] == "street" else "miscellaneous"
                    )
                    if cat not in COVERAGE_CATEGORIES:
                        cat = "miscellaneous"
                    dl_p = download_selected_clip(cand, footage_dir / cat)
                    if not dl_p:
                        continue
                    ana = analyze_video_local(dl_p)
                    sem = {
                        "visual_description": cand.get("title") or q,
                        "subjects": [shot["subject"]],
                        "actions": [shot["action"]],
                        "objects": rec["subjects"].get("objects") or [],
                        "environment": rec["environment"]["environment_name"],
                        "location_type": rec["environment"]["location_type"],
                        "time_of_day": rec["environment"]["time_of_day"],
                        "shot_scale": shot["shot_scale"],
                        "tags": q.lower().split(),
                    }
                    entry = register_footage_asset(
                        index,
                        dl_p,
                        category=cat,
                        source=str(cand.get("source") or "external"),
                        source_url=str(cand.get("source_url") or ""),
                        original_video_url=str(cand.get("download_url") or ""),
                        license_name=str(cand.get("license") or ""),
                        commercial_permission=bool(cand.get("commercial_permission")),
                        attribution_required=bool(cand.get("attribution_required")),
                        attribution_text=str(cand.get("attribution_text") or ""),
                        analysis=ana,
                        semantics=sem,
                    )
                    if entry["asset_id"] not in seen_ids:
                        seen_ids.add(entry["asset_id"])
                        candidate_pool.append(entry)
                if len(candidate_pool) >= len(plan["shots"]) + 2:
                    break

    save_footage_index(index, index_path)
    match_report = match_continuity_sequence(plan, candidate_pool)
    edited_shots = prepare_continuity_shots(match_report, work_dir, allow_network_fallback=allow_network)

    return {
        "shot_plan": plan,
        "match_report": match_report,
        "edited_shots": edited_shots,
    }
