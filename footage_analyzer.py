"""Local FFmpeg/Pixel-Stat Footage Understanding Engine + Selective Vision Enrichment."""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from model_router import ModelRouter

BASE_DIR = Path(__file__).resolve().parent
THUMBS_DIR = BASE_DIR / ".cache" / "footage_thumbs"


def _parse_fps(rate_str: str) -> float:
    if "/" in (rate_str or ""):
        try:
            a, b = rate_str.split("/", 1)
            return round(float(a) / max(1.0, float(b)), 2)
        except Exception:
            return 30.0
    try:
        return round(float(rate_str or 30.0), 2)
    except Exception:
        return 30.0


def probe_video_metadata(video_path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe or not video_path.exists():
        return {"duration": 0.0, "width": 0, "height": 0, "fps": 0.0, "aspect_ratio": "unknown", "has_embedded_audio": False}
    proc = subprocess.run(
        [ffprobe, "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", str(video_path)],
        capture_output=True, text=True, timeout=25, check=False,
    )
    if proc.returncode != 0:
        return {"duration": 0.0, "width": 0, "height": 0, "fps": 0.0, "aspect_ratio": "unknown", "has_embedded_audio": False}
    info = json.loads(proc.stdout or "{}")
    streams = info.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    w = int((v or {}).get("width") or 0)
    h = int((v or {}).get("height") or 0)
    dur = float((info.get("format") or {}).get("duration") or (v or {}).get("duration") or 0.0)
    fps = _parse_fps(str((v or {}).get("r_frame_rate") or "30/1"))
    ratio = round(w / h, 2) if h > 0 else 0.0
    if 0.5 <= ratio <= 0.65:
        ar = "9:16"
    elif 0.9 <= ratio <= 1.1:
        ar = "1:1"
    elif 1.6 <= ratio <= 1.9:
        ar = "16:9"
    else:
        ar = f"{w}:{h}" if w and h else "unknown"
    return {
        "duration": round(dur, 2),
        "width": w,
        "height": h,
        "fps": fps,
        "aspect_ratio": ar,
        "has_embedded_audio": bool(a),
        "file_size_bytes": video_path.stat().st_size,
    }


def detect_usable_window(video_path: Path, duration: float) -> tuple[float, float]:
    """Find cleanest unbroken action span avoiding black intro/outro or jump cuts."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or duration <= 1.0:
        return 0.0, max(0.0, duration)
    bd = subprocess.run(
        [ffmpeg, "-i", str(video_path), "-vf", "blackdetect=d=0.25:pix_th=0.08", "-f", "null", "-"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    start_sec = 0.0
    end_sec = duration
    for b_st, b_en in re.findall(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)", bd.stderr or ""):
        s_f, e_f = float(b_st), float(b_en)
        if s_f < 0.8:
            start_sec = max(start_sec, e_f + 0.08)
        elif e_f > duration - 0.8:
            end_sec = min(end_sec, s_f - 0.08)
    if end_sec - start_sec < 0.8:
        return 0.0, duration
    return round(start_sec, 2), round(end_sec, 2)


def analyze_video_local(
    video_path: Path,
    thumbs_dir: Path = THUMBS_DIR,
) -> dict[str, Any]:
    """Analyze resolution, color palette, contrast, saturation, motion, screen direction & cache thumbnail locally."""
    meta = probe_video_metadata(video_path)
    dur = float(meta["duration"] or 0.0)
    u_start, u_end = detect_usable_window(video_path, dur)
    ffmpeg = shutil.which("ffmpeg")

    brightness = 0.5
    contrast = 0.4
    saturation = 0.4
    motion_score = 0.25
    screen_direction = "static"
    lighting = "neutral"
    dominant_colors = ["#1f2937"]
    thumb_path = ""

    if ffmpeg and dur > 0.2:
        # 1) Extract small downsampled raw RGB24 frames cleanly into memory (zero OpenCV/numpy needed)
        fw, fh = 32, 18
        sample_fps = min(4.0, max(1.0, 10.0 / max(1.0, dur)))
        proc = subprocess.run(
            [
                ffmpeg, "-v", "error", "-ss", str(u_start), "-t", str(min(8.0, max(0.8, u_end - u_start))),
                "-i", str(video_path),
                "-vf", f"fps={sample_fps},scale={fw}:{fh}",
                "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
            ],
            capture_output=True, timeout=30, check=False,
        )
        raw = proc.stdout or b""
        frame_bytes = fw * fh * 3
        n_frames = len(raw) // frame_bytes
        if n_frames >= 1:
            lumas: list[float] = []
            sats: list[float] = []
            sum_r = sum_g = sum_b = 0.0
            px_count = n_frames * fw * fh
            frame_luma_grids: list[list[float]] = []

            for fi in range(n_frames):
                chunk = raw[fi * frame_bytes : (fi + 1) * frame_bytes]
                grid: list[float] = []
                for p in range(0, frame_bytes, 3):
                    r, g, b = chunk[p] / 255.0, chunk[p + 1] / 255.0, chunk[p + 2] / 255.0
                    sum_r += r
                    sum_g += g
                    sum_b += b
                    lum = 0.299 * r + 0.587 * g + 0.114 * b
                    lumas.append(lum)
                    grid.append(lum)
                    cmax = max(r, g, b)
                    cmin = min(r, g, b)
                    sats.append((cmax - cmin) / cmax if cmax > 0.02 else 0.0)
                frame_luma_grids.append(grid)

            brightness = round(sum(lumas) / max(1, len(lumas)), 3)
            var = sum((x - brightness) ** 2 for x in lumas) / max(1, len(lumas))
            contrast = round(min(1.0, math.sqrt(var) * 3.2), 3)
            saturation = round(sum(sats) / max(1, len(sats)), 3)
            avg_r = int((sum_r / max(1, px_count)) * 255)
            avg_g = int((sum_g / max(1, px_count)) * 255)
            avg_b = int((sum_b / max(1, px_count)) * 255)
            dominant_colors = [f"#{avg_r:02x}{avg_g:02x}{avg_b:02x}"]

            if brightness < 0.30:
                lighting = "dark_moody"
            elif avg_r > avg_b + 18:
                lighting = "warm"
            elif avg_b > avg_r + 18:
                lighting = "cool"
            elif brightness > 0.68:
                lighting = "bright_day"
            else:
                lighting = "neutral"

            # Horizontal motion centroid drift (left->right vs right->left vs static)
            if len(frame_luma_grids) >= 2:
                diffs: list[float] = []
                cx_series: list[float] = []
                for idx in range(len(frame_luma_grids) - 1):
                    g1, g2 = frame_luma_grids[idx], frame_luma_grids[idx + 1]
                    total_d = 0.0
                    weighted_x = 0.0
                    for cell_i, (v1, v2) in enumerate(zip(g1, g2)):
                        d = abs(v2 - v1)
                        total_d += d
                        x_norm = (cell_i % fw) / max(1, fw - 1)
                        weighted_x += d * x_norm
                    diffs.append(total_d / (fw * fh))
                    if total_d > 0.2:
                        cx_series.append(weighted_x / total_d)
                motion_score = round(min(1.0, (sum(diffs) / len(diffs)) * 5.0), 3)
                if motion_score >= 0.035 and len(cx_series) >= 2:
                    dx = cx_series[-1] - cx_series[0]
                    if dx >= 0.06:
                        screen_direction = "left_to_right"
                    elif dx <= -0.06:
                        screen_direction = "right_to_left"

        # 2) Cache representative mid-clip thumbnail
        thumbs_dir.mkdir(parents=True, exist_ok=True)
        t_name = f"{hashlib.sha1(str(video_path).encode()).hexdigest()[:12]}.jpg"
        t_out = thumbs_dir / t_name
        mid_ts = round((u_start + u_end) / 2.0, 2)
        if not t_out.exists():
            subprocess.run(
                [ffmpeg, "-y", "-ss", str(mid_ts), "-i", str(video_path), "-frames:v", "1", "-q:v", "5", str(t_out)],
                capture_output=True, timeout=20, check=False,
            )
        if t_out.exists() and t_out.stat().st_size > 500:
            thumb_path = str(t_out)

    return {
        **meta,
        "usable_start_sec": u_start,
        "usable_end_sec": u_end,
        "brightness": brightness,
        "contrast": contrast,
        "saturation": saturation,
        "dominant_colors": dominant_colors,
        "lighting": lighting,
        "motion_score": motion_score,
        "screen_direction": screen_direction,
        "camera_motion": "moving" if motion_score > 0.28 else "static",
        "thumbnail_path": thumb_path,
    }


def enrich_clip_semantics_with_vision(
    asset: dict[str, Any],
    use_vision_model: bool = False,
) -> dict[str, Any]:
    """Optionally enrich clip semantics via cached vision call; falls back to existing tags without APIs."""
    if asset.get("visual_description") and asset.get("subjects"):
        return asset
    if not use_vision_model:
        return asset
    thumb = Path(str(asset.get("thumbnail_path") or ""))
    if not thumb.exists():
        return asset
    router = ModelRouter()
    if not (router.groq_key or router.gemini_keys):
        return asset
    prompt = (
        "Inspect this video frame and return strict JSON describing its filmmaking attributes: "
        '{"visual_description": "...", "subjects": ["..."], "actions": ["..."], "objects": ["..."], '
        '"environment": "street|park|office|bedroom|alley|nature|studio", '
        '"location_type": "outdoor|indoor", "shot_scale": "wide|medium|close_up", '
        '"camera_angle": "eye_level|low|high|overhead", "mood": "calm|tense|comedic|eerie|energetic", '
        '"suitable_situations": ["..."]}'
    )
    try:
        res = router.generate_json(prompt, capability="vision_critic", temperature=0.2, max_tokens=300, image_paths=[thumb])
        for k in ("visual_description", "subjects", "actions", "objects", "environment", "location_type", "shot_scale", "camera_angle", "mood", "suitable_situations"):
            if res.get(k):
                asset[k] = res[k]
    except Exception:
        pass
    return asset
