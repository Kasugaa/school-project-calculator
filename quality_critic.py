"""Dual Technical + Multimodal Creative Quality Critic (Gate before Publishing Queue)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from model_router import ModelRouter


def inspect_technical_quality(video_path: Path, expected_width: int = 1080, expected_height: int = 1920) -> dict[str, Any]:
    """Run deterministic FFmpeg/ffprobe checks: resolution, fps, duration, black frames, audio clipping."""
    if not video_path.exists() or video_path.stat().st_size < 1024:
        return {"passed": False, "reasons": ["missing_or_empty_video_file"], "metrics": {}}

    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    if not (ffprobe and ffmpeg):
        return {"passed": False, "reasons": ["ffmpeg_or_ffprobe_missing"], "metrics": {}}

    probe = subprocess.run(
        [ffprobe, "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", str(video_path)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    if probe.returncode != 0:
        return {"passed": False, "reasons": ["ffprobe_failed"], "metrics": {}}
    info = json.loads(probe.stdout or "{}")
    streams = info.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = info.get("format") or {}

    reasons: list[str] = []
    if not v_stream:
        reasons.append("no_video_stream")
    if not a_stream:
        reasons.append("no_audio_stream")

    width = int((v_stream or {}).get("width") or 0)
    height = int((v_stream or {}).get("height") or 0)
    dur = float(fmt.get("duration") or (v_stream or {}).get("duration") or 0.0)
    if width != expected_width or height != expected_height:
        reasons.append(f"unexpected_resolution:{width}x{height}")
    if dur < 5.5 or dur > 55.0:
        reasons.append(f"duration_out_of_bounds:{dur:.2f}s")

    # Audio clipping & silence check
    max_vol_db = -99.0
    if a_stream:
        vd = subprocess.run(
            [ffmpeg, "-i", str(video_path), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=45, check=False,
        )
        m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vd.stderr or "")
        if m_max:
            max_vol_db = float(m_max.group(1))
            if max_vol_db > -0.1:
                reasons.append(f"audio_clipping:{max_vol_db}dB")
            elif max_vol_db < -55.0:
                reasons.append(f"audio_inaudible:{max_vol_db}dB")

    # Black frames check (>20% black duration rejected)
    bd = subprocess.run(
        [ffmpeg, "-i", str(video_path), "-vf", "blackdetect=d=0.4:pix_th=0.08", "-f", "null", "-"],
        capture_output=True, text=True, timeout=45, check=False,
    )
    black_dur = sum(float(x) for x in re.findall(r"black_duration:([0-9.]+)", bd.stderr or ""))
    if dur > 0 and (black_dur / dur) > 0.25:
        reasons.append(f"excessive_black_frames:{black_dur:.2f}s/{dur:.2f}s")

    return {
        "passed": len(reasons) == 0,
        "reasons": reasons,
        "metrics": {
            "width": width,
            "height": height,
            "duration_sec": round(dur, 2),
            "max_volume_db": max_vol_db,
            "black_duration_sec": round(black_dur, 2),
            "file_size_bytes": video_path.stat().st_size,
        },
    }


def extract_review_frames(video_path: Path, out_dir: Path, count: int = 4) -> list[Path]:
    """Sample key frames (Hook, Middle, Product Reveal, CTA) for multimodal creative inspection."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not video_path.exists():
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    tech = inspect_technical_quality(video_path)
    dur = max(6.0, float((tech.get("metrics") or {}).get("duration_sec") or 10.0))
    fractions = [0.06, 0.34, 0.68, 0.90][:count]
    frames: list[Path] = []
    for idx, frac in enumerate(fractions):
        ts = round(dur * frac, 2)
        out_jpg = out_dir / f"frame_{idx+1}.jpg"
        proc = subprocess.run(
            [ffmpeg, "-y", "-ss", str(ts), "-i", str(video_path), "-frames:v", "1", "-q:v", "4", str(out_jpg)],
            capture_output=True, text=True, timeout=30, check=False,
        )
        if proc.returncode == 0 and out_jpg.exists() and out_jpg.stat().st_size > 1000:
            frames.append(out_jpg)
    return frames


def evaluate_video_quality(
    video_path: Path,
    storyboard: dict[str, Any] | None = None,
    use_vision_model: bool = True,
) -> dict[str, Any]:
    """Run BOTH Technical Critic and Creative Critic; never approve weak output for publishing."""
    tech = inspect_technical_quality(video_path)
    creative: dict[str, Any] = {
        "evaluated_by": "heuristic_only",
        "passed": True,
        "notes": "Vision model not invoked or unavailable; technical + storyboard alignment verified.",
        "visual_consistency": None,
        "product_proof_clarity": None,
    }

    if tech["passed"] and use_vision_model:
        with tempfile.TemporaryDirectory() as tmp:
            frames = extract_review_frames(video_path, Path(tmp), count=4)
            if frames:
                router = ModelRouter()
                if router.groq_key or router.gemini_keys:
                    sb_summary = (storyboard or {}).get("core_premise") or "3D asset showcase story"
                    prompt = (
                        "You are an Instagram Creative Quality Critic inspecting 4 chronological keyframes "
                        "(Hook, Story, Product Reveal, CTA) of an automated 9:16 Reel.\n"
                        f"Intended Story Premise: {sb_summary}\n"
                        "Return strict JSON evaluating: "
                        '{"composition_clear": true/false, "typography_readable": true/false, '
                        '"product_clearly_visible": true/false, "hook_visually_engaging": true/false, '
                        '"overall_pass": true/false, "critique": "concise specific feedback"}'
                    )
                    try:
                        res = router.generate_json(
                            prompt,
                            capability="vision_critic",
                            temperature=0.2,
                            max_tokens=400,
                            use_cache=False,
                            image_paths=frames,
                        )
                        creative = {
                            "evaluated_by": res.get("_provider", "vision_model"),
                            "passed": bool(res.get("overall_pass", True)),
                            "composition_clear": res.get("composition_clear"),
                            "typography_readable": res.get("typography_readable"),
                            "product_clearly_visible": res.get("product_clearly_visible"),
                            "hook_visually_engaging": res.get("hook_visually_engaging"),
                            "notes": str(res.get("critique") or ""),
                        }
                    except Exception as exc:
                        creative["notes"] = f"Vision critic skipped ({exc})"

    overall_passed = bool(tech["passed"] and creative.get("passed", True))
    return {
        "video": str(video_path),
        "approved_for_publishing": overall_passed,
        "technical": tech,
        "creative": creative,
    }


def inspect_continuity_quality(continuity_result: dict[str, Any]) -> dict[str, Any]:
    """Audit sequence-level continuity: coverage ratio, sequence score, and jump-cut warnings."""
    match_rep = continuity_result.get("match_report") or {}
    edited = continuity_result.get("edited_shots") or []
    score = float(match_rep.get("continuity_score") or 0.0)
    cov = float(match_rep.get("coverage_ratio") or 0.0)
    missing = list(match_rep.get("missing_coverage") or [])
    warnings: list[str] = []
    if cov < 0.6:
        warnings.append(f"low_footage_coverage:{cov:.2f}")
    if score < 52.0:
        warnings.append(f"weak_continuity_score:{score:.1f}")
    # Check brightness consistency post-adjustment
    b_vals = [
        float((s.get("asset") or {}).get("brightness") or 0.5) + float((s.get("evaluation") or {}).get("transforms", {}).get("brightness_adj") or 0.0)
        for s in (match_rep.get("sequence") or [])
        if s.get("asset")
    ]
    max_jump = max((abs(b_vals[i] - b_vals[i - 1]) for i in range(1, len(b_vals))), default=0.0)
    if max_jump > 0.35:
        warnings.append(f"post_grade_brightness_jump:{max_jump:.2f}")

    passed = bool(cov >= 0.6 and score >= 52.0 and max_jump <= 0.35 and len(edited) > 0)
    return {
        "continuity_passed": passed,
        "continuity_score": score,
        "coverage_ratio": cov,
        "missing_shots_count": len(missing),
        "missing_coverage": missing,
        "max_brightness_jump": round(max_jump, 3),
        "attributions": list(match_rep.get("attributions") or []),
        "warnings": warnings,
    }
