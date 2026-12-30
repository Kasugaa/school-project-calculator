"""Cloud Ad Studio: AI Script + Edge-TTS Voiceover + FFmpeg Reels Editor ($0 Stack)."""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
PRODUCTS_PATH = BASE_DIR / "products.json"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from ad_brain import (  # noqa: E402
    DEFAULT_STYLES,
    KASUGA_RETRO_STYLES,
    is_script_duplicate,
    load_ad_brain,
    pick_winning_angle,
    pick_winning_style,
    record_used_script,
    save_ad_brain,
)
from asset_library import (  # noqa: E402
    SPRITES_DIR,
    download_verified_media,
    ensure_visual_asset_library,
    normalize_gif_to_mp4,
    search_openverse_images,
)
from continuity_editor import run_automated_scene_workflow  # noqa: E402
from model_router import ModelRouter  # noqa: E402
from music_intelligence import select_approved_local_music  # noqa: E402
from quality_critic import evaluate_video_quality, inspect_continuity_quality  # noqa: E402
from sonic_intelligence import (  # noqa: E402
    master_background_music,
    master_voice_audio,
    select_sfx_for_intent,
)
from story_engine import enrich_scene_blueprint  # noqa: E402

VOICES = (
    "en-US-BrianMultilingualNeural",
    "en-US-AvaMultilingualNeural",
    "en-US-EmmaMultilingualNeural",
    "en-US-AndrewMultilingualNeural",
)

ANGLES = (
    "pain_point",
    "speed_hack",
    "before_after",
    "comparison",
    "curiosity",
)

FALLBACK_SCRIPTS: dict[str, list[str]] = {
    "props": [
        "You finally sit down to test your level, and spend three nights modeling crates and street signs instead of gameplay. Drop one hundred seventy plus FBX props into any 3D app in minutes. Comment PROPS to get the link.",
        "Every indie horror map dies in the blockout phase when the streets look empty. Fill the whole scene with one hundred seventy plus ready FBX props tonight. Comment PROPS for the link.",
    ],
    "su3yaki": [
        "You spend hours wiring thirty shader nodes and your scene still looks like a bad filter instead of a real PS1 game. Drop any 3D model into SU3YAKI and export real retro renders in one click. Comment PS1 to get the link.",
    ],
    "anime": [
        "You want to prototype an anime combat game this weekend, not spend three weeks fixing broken weights on one character. Drop one hundred fifty plus ready-to-animate characters into Blender or Unity right away. Comment ANIME to get the link.",
        "Nothing kills momentum faster than rigging one character for forty hours before writing a single line of code. Grab one hundred fifty plus game-ready 3D anime characters for Blender and Unity. Comment ANIME for the link.",
    ],
    "buildings_45": [
        "Building one city block from scratch eats an entire month before the player even walks down the street. Drop forty five plus FBX buildings into any 3D software today. Comment 45 to get the link.",
    ],
    "buildings_50": [
        "Your horror game needs a whole abandoned town, not two gray boxes in an empty map. Drop fifty plus abandoned FBX buildings into any 3D software right now. Comment 50 to get the link.",
    ],
    "interior": [
        "Modeling every hallway, door, and room by hand stalls your whole game before the first playtest. Snap together Modular Interiors Volume Zero in any 3D software in minutes. Comment INTERIOR to get the link.",
    ],
    "japanese": [
        "One detailed Japanese street shouldn't cost you three weeks of modeling rooftops by hand. Drop thirty plus Japanese FBX houses and apartments into any 3D software today. Comment JAPANESE to get the link.",
    ],
}


def load_products(path: Path = PRODUCTS_PATH) -> dict[str, dict[str, Any]]:
    """Load product definitions from products.json."""
    return json.loads(path.read_text(encoding="utf-8"))


def _strip_prices(text: str) -> str:
    """Remove any accidental dollar amounts so ads never quote prices."""
    cleaned = re.sub(r"\$\s*\d+(?:\.\d+)?", "", text)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


IG_REEL_FALLBACK_TRENDS = [
    "Opening Blender at 2 AM to test a game idea and getting stuck modeling background props for 3 days",
    "Why empty horror streets kill player immersion in the first 5 seconds",
    "Shipping a playable vertical slice in one weekend instead of modeling every room from scratch",
    "PS1 retro horror look without spending hours fighting shader nodes",
    "Skipping 40 hours of character rigging so you can actually build gameplay",
]


def fetch_live_trends(max_items: int = 8) -> list[str]:
    """Load proven Instagram Reels topics/hooks from Push Man brains + IG short-form fallbacks."""
    scored: list[tuple[float, str]] = []
    push_man_dir = BASE_DIR.parent / "Automatic Social Media Push Man"
    brains_dir = push_man_dir / "brains"
    if brains_dir.is_dir():
        for bfile in sorted(brains_dir.glob("*.json")):
            try:
                data = json.loads(bfile.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for post in data.get("posts") or []:
                cap = str(post.get("caption") or "").strip().splitlines()[0] if post.get("caption") else ""
                score = float(post.get("brain_score") or post.get("plays") or 0.0)
                if cap and len(cap) >= 12:
                    scored.append((score, cap[:90]))
    qfile = push_man_dir / "upcoming_queue.json"
    if qfile.is_file():
        try:
            qdata = json.loads(qfile.read_text(encoding="utf-8"))
            for row in qdata if isinstance(qdata, list) else (qdata.get("queue") or []):
                topic = str(row.get("topic") or row.get("caption") or "").strip().splitlines()[0]
                if topic and len(topic) >= 12:
                    scored.append((5.0, topic[:90]))
        except (OSError, json.JSONDecodeError):
            pass

    scored.sort(key=lambda item: item[0], reverse=True)
    seen: set[str] = set()
    topics: list[str] = []
    for _, text in scored:
        key = text.lower()
        if key not in seen:
            seen.add(key)
            topics.append(text)
    for fallback in IG_REEL_FALLBACK_TRENDS:
        if len(topics) >= max_items:
            break
        if fallback.lower() not in seen:
            seen.add(fallback.lower())
            topics.append(fallback)
    return topics[:max_items]


def _build_unique_fallback_script(
    product_key: str,
    product_cfg: dict[str, Any],
    brain: dict[str, Any] | None,
) -> str:
    """Compose a fresh, never-repeated fallback script when Gemini is unavailable or duplicates."""
    cta_kw = product_cfg["cta_keyword"]
    formats = product_cfg["formats"]
    highlights = list(product_cfg.get("highlights") or [product_cfg["name"]])
    hooks = [
        "You sit down to build gameplay and end up modeling background filler for three nights.",
        "Nothing kills a weekend game prototype faster than staring at an empty gray blockout.",
        "Every dev knows the pain of spending forty hours on assets before testing one mechanic.",
        "Your scene feels dead when every street and room is still a placeholder cube.",
        "Stop losing your whole week to repetitive modeling when you should be shipping.",
    ]
    ctas = [
        f"Comment {cta_kw} to get the link.",
        f"Comment {cta_kw} and I will send the link.",
        f"Drop {cta_kw} in the comments for the link.",
        f"Comment {cta_kw} for direct access.",
    ]
    pool = list(FALLBACK_SCRIPTS.get(product_key) or [])
    for candidate in pool:
        if not (brain and is_script_duplicate(brain, candidate)):
            return candidate
    random.shuffle(hooks)
    random.shuffle(highlights)
    random.shuffle(ctas)
    for h in hooks:
        for hl in highlights:
            for c in ctas:
                cand = _strip_prices(f"{h} {hl} ready for {formats}. {c}")
                if not (brain and is_script_duplicate(brain, cand)):
                    return cand
    return _strip_prices(f"{random.choice(hooks)} {highlights[0]} for {formats}. {random.choice(ctas)}")


def generate_ad_story(
    product_key: str,
    product_cfg: dict[str, Any],
    angle: str = "pain_point",
    gemini_api_key: str = "",
    trends: list[str] | None = None,
    brain: dict[str, Any] | None = None,
) -> tuple[str, list[str], str]:
    """Return (script_text, gif_queries_per_beat, source) building indirect demand via 3 story beats."""
    name = product_cfg["name"]
    cta_kw = product_cfg["cta_keyword"]
    formats = product_cfg["formats"]
    highlights = "; ".join(product_cfg.get("highlights") or [])
    trend_block = "\n".join(f"- {t}" for t in (trends or [])[:4])
    recent_used = list((brain or {}).get("used_scripts") or [])[-8:]
    avoid_block = "\n".join(f"- {s[:90]}" for s in recent_used)

    if gemini_api_key:
        prompt = (
            f"Write a 12-to-14 second vertical Instagram Reel story (26-38 words total) that makes an indie game dev "
            f"DEMAND this solution naturally before the product is even revealed.\n"
            f"Product (reveal ONLY in the solution line): {name}\n"
            f"Compatibility: {formats}\n"
            f"Facts: {highlights}\n"
            f"Angle: {angle}\n"
            + (f"Themes:\n{trend_block}\n" if trend_block else "")
            + (f"STRICT DO NOT REPEAT these recent scripts:\n{avoid_block}\n" if avoid_block else "")
            + f"Return ONLY valid JSON with this exact schema:\n"
            f'{{"beat1": {{"line": "...", "gif_query": "2-3 word animated reaction gif search"}}, '
            f'"beat2": {{"line": "...", "gif_query": "2-3 word animated reaction gif search"}}, '
            f'"beat3": {{"line": "...", "gif_query": "2-3 word animated reaction gif search"}}, '
            f'"solution": "... Comment {cta_kw} to get the link."}}\n'
            f"Rules:\n"
            f"- Beat 1: Specific late-night or weekend gamedev moment (NO 'POV:', NO 'Me when').\n"
            f"- Beat 2: The frustrating wall that hits (modeling/rigging/empty level) before gameplay even starts.\n"
            f"- Beat 3: Realization that makes the viewer want a shortcut right now (do NOT name the product yet).\n"
            f"- Solution: Short reveal of {name} ({formats}) + Comment {cta_kw} to get the link.\n"
            f"- STRICT: NEVER mention 'AI', 'artificial intelligence', 'sale', 'discount', 'POV', or dollar prices."
        )
        for model in ("gemini-3.5-flash-lite", "gemini-3.8-flash"):
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={gemini_api_key}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.95,
                    "maxOutputTokens": 512,
                    "responseMimeType": "application/json",
                },
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                raw_txt = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                parsed = json.loads(str(raw_txt))
                lines = [
                    str((parsed.get("beat1") or {}).get("line") or "").strip(),
                    str((parsed.get("beat2") or {}).get("line") or "").strip(),
                    str((parsed.get("beat3") or {}).get("line") or "").strip(),
                    str(parsed.get("solution") or "").strip(),
                ]
                queries = [
                    str((parsed.get("beat1") or {}).get("gif_query") or "coding late night").strip(),
                    str((parsed.get("beat2") or {}).get("gif_query") or "frustrated computer").strip(),
                    str((parsed.get("beat3") or {}).get("gif_query") or "mind blown").strip(),
                ]
                script = _strip_prices(" ".join(l for l in lines if l).replace('"', ""))
                if (
                    len(script.split()) >= 16
                    and cta_kw.lower() in script.lower()
                    and not re.search(r"\b(ai|artificial intelligence|sale|discount|pov)\b", script, re.I)
                    and not (brain and is_script_duplicate(brain, script))
                ):
                    return script, queries, model
            except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError, TypeError):
                continue

    fb_script = _build_unique_fallback_script(product_key, product_cfg, brain)
    return fb_script, ["coding late night", "frustrated developer", "excited relief"], "fallback_template"


def generate_ad_script(
    product_key: str,
    product_cfg: dict[str, Any],
    angle: str = "pain_point",
    gemini_api_key: str = "",
    trends: list[str] | None = None,
    brain: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Return (script_text, source) using 3-beat story generator + strict no-repeat fallback."""
    script, _, src = generate_ad_story(
        product_key, product_cfg, angle=angle, gemini_api_key=gemini_api_key, trends=trends, brain=brain,
    )
    return script, src


def _fmt_ass_time(seconds: float) -> str:
    """Format seconds as H:MM:SS.cs for ASS subtitles."""
    sec = max(0.0, seconds)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass_subtitles(
    word_timings: list[dict[str, Any]],
    fallback_text: str,
    total_duration: float,
    ass_path: Path,
    cta_keyword: str = "",
    words_per_chunk: int = 3,
) -> Path:
    """Generate IG-Reels safe-zone ASS subtitles (Montserrat) plus a held center-screen CTA."""
    # Safe zone: MarginL=90, MarginR=160 (avoids right-side IG icons), MarginV=560 (above bottom IG caption/audio UI)
    # Note: ASS colours are &HAABBGGRR (BGR). &H0000D7FF = bright gold/yellow, &H00FFFFFF = white, &H00000000 = black.
    # Always use BorderStyle=1 (crisp outline + shadow); BorderStyle=3 turns OutlineColour into a solid black box.
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Montserrat,74,&H00FFFFFF,&H0000D7FF,&H00000000,&H80000000,"
        "-1,0,0,0,100,100,0,0,1,7,3,2,90,160,560,1\n"
        "Style: CTA,Montserrat,104,&H0000D7FF,&H00FFFFFF,&H00000000,&H90000000,"
        "-1,0,0,0,100,100,2,0,1,10,4,5,80,140,0,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events: list[str] = []
    cta_start = max(0.0, total_duration - 3.2)
    if word_timings:
        for w in word_timings:
            if w["word"].strip().lower().startswith("comment"):
                cta_start = w["start"]
        for i in range(0, len(word_timings), words_per_chunk):
            chunk = word_timings[i : i + words_per_chunk]
            start = chunk[0]["start"]
            end = chunk[-1]["end"]
            if i + words_per_chunk < len(word_timings):
                end = max(end, word_timings[i + words_per_chunk]["start"] - 0.02)
            text = " ".join(w["word"] for w in chunk).upper().replace(",", "")
            events.append(f"Dialogue: 0,{_fmt_ass_time(start)},{_fmt_ass_time(end)},Default,,0,0,0,,{text}")
    else:
        words = fallback_text.split()
        chunks = [words[i : i + words_per_chunk] for i in range(0, len(words), words_per_chunk)]
        step = max(0.4, total_duration / max(1, len(chunks)))
        for idx, ch in enumerate(chunks):
            start = idx * step
            end = min(total_duration, (idx + 1) * step)
            text = " ".join(ch).upper()
            events.append(f"Dialogue: 0,{_fmt_ass_time(start)},{_fmt_ass_time(end)},Default,,0,0,0,,{text}")

    if cta_keyword:
        cta_end = total_duration + 0.5
        events.append(
            f'Dialogue: 1,{_fmt_ass_time(cta_start)},{_fmt_ass_time(cta_end)},CTA,,0,0,0,,COMMENT "{cta_keyword.upper()}"'
        )

    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return ass_path


KOKORO_VOICES = ("am_michael", "af_heart", "bm_george", "af_bella")


def synthesize_kokoro_tts(text: str, mp3_path: Path, voice_name: str = "") -> bool:
    """Synthesize natural open-source voiceover via local Kokoro-82M ONNX (0 API cost)."""
    model_path = BASE_DIR / "models" / "kokoro-v1.0.onnx"
    voices_path = BASE_DIR / "models" / "voices-v1.0.bin"
    if not (model_path.exists() and voices_path.exists()):
        return False
    try:
        import soundfile as sf
        from kokoro_onnx import Kokoro

        kokoro = Kokoro(str(model_path), str(voices_path))
        chosen = voice_name or random.choice(KOKORO_VOICES)
        clean_text = re.sub(r"[—–]+", ", ", text)
        clean_text = re.sub(r"\s+", " ", clean_text).strip()
        samples, sample_rate = kokoro.create(clean_text, voice=chosen, speed=1.0, lang="en-us")
        wav_path = mp3_path.with_suffix(".wav")
        sf.write(str(wav_path), samples, sample_rate)
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(wav_path),
                "-af",
                "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB:"
                "stop_periods=-1:stop_duration=0.14:stop_threshold=-42dB,"
                "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-c:a", "libmp3lame", "-b:a", "192k", str(mp3_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wav_path.unlink(missing_ok=True)
        return mp3_path.exists() and mp3_path.stat().st_size > 1000
    except Exception:
        return False


async def _synthesize_edge_tts_async(text: str, voice: str, mp3_path: Path) -> list[dict[str, Any]]:
    import edge_tts  # imported lazily so unit tests run without edge_tts installed

    communicate = edge_tts.Communicate(text, voice, rate="+5%")
    timings: list[dict[str, Any]] = []
    with mp3_path.open("wb") as fp:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                fp.write(chunk["data"])
            elif ctype == "WordBoundary":
                start = float(chunk["offset"]) / 10_000_000.0
                dur = float(chunk["duration"]) / 10_000_000.0
                word = str(chunk.get("text") or "").strip()
                if word:
                    timings.append({"word": word, "start": start, "end": start + max(0.12, dur)})
    return timings


def synthesize_voice_and_timings(text: str, voice: str, mp3_path: Path) -> list[dict[str, Any]]:
    """Synthesize voiceover MP3 and extract word-level timings using edge-tts."""
    return asyncio.run(_synthesize_edge_tts_async(text, voice, mp3_path))


def _probe_duration(media_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return max(1.0, float(out))


def render_video_ffmpeg(
    clip_paths: list[Path],
    voice_mp3: Path | None,
    ass_path: Path,
    out_mp4: Path,
    music_path: Path | None = None,
    fixed_duration: float = 12.0,
) -> Path:
    """Cut fast-paced 9:16 segments from videos/GIFs/images, mix audio, and burn ASS captions."""
    if not clip_paths:
        raise ValueError("No raw media clips available to render ad.")

    voice_dur = _probe_duration(voice_mp3) if (voice_mp3 and voice_mp3.exists()) else fixed_duration
    target_dur = voice_dur + 0.5
    seg_len = 1.6

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        segments: list[Path] = []
        elapsed = 0.0
        pool = list(clip_paths)
        random.shuffle(pool)
        idx = 0
        blur_9x16 = (
            "split[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:3,eq=brightness=-0.08[b];"
            "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[f];"
            "[b][f]overlay=(W-w)/2:(H-h)/2,"
            "drawbox=x=0:y=ih*0.36:w=iw:h=ih*0.44:color=black@0.22:t=fill,"
            "fade=t=in:st=0:d=0.10,fps=30,format=yuv420p"
        )
        while elapsed < target_dur:
            src = pool[idx % len(pool)]
            ext = src.suffix.lower()
            cur_len = 1.25 if idx < 2 else seg_len
            take = min(cur_len, max(0.6, target_dur - elapsed))
            seg_file = tmp / f"seg_{idx:03d}.mp4"
            if ext == ".gif":
                cmd_seg = [
                    "ffmpeg", "-y", "-ignore_loop", "0", "-t", f"{take:.2f}", "-i", str(src),
                    "-vf", blur_9x16, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(seg_file),
                ]
            elif ext in {".png", ".jpg", ".jpeg", ".webp"}:
                frames = max(18, int(round(take * 30)))
                img_filter = (
                    f"scale=1280:-2,zoompan=z='min(zoom+0.0022,1.16)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                    f"d={frames}:s=1080x1920:fps=30,"
                    "drawbox=x=0:y=ih*0.36:w=iw:h=ih*0.44:color=black@0.22:t=fill,"
                    "fade=t=in:st=0:d=0.10,format=yuv420p"
                )
                cmd_seg = [
                    "ffmpeg", "-y", "-loop", "1", "-t", f"{take:.2f}", "-i", str(src),
                    "-vf", img_filter, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(seg_file),
                ]
            else:
                src_dur = _probe_duration(src)
                max_start = max(0.0, src_dur - take - 0.1)
                start_at = random.uniform(0.0, max_start) if max_start > 0.2 else 0.0
                cmd_seg = [
                    "ffmpeg", "-y", "-ss", f"{start_at:.2f}", "-t", f"{take:.2f}", "-i", str(src),
                    "-vf", blur_9x16, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(seg_file),
                ]
            subprocess.run(cmd_seg, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            segments.append(seg_file)
            elapsed += take
            idx += 1

        concat_txt = tmp / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in segments),
            encoding="utf-8",
        )
        video_only = tmp / "video_only.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(video_only)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # Escape colon/backslash for FFmpeg subtitles filter
        ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
        cmd = ["ffmpeg", "-y", "-i", str(video_only)]
        if voice_mp3 and voice_mp3.exists() and music_path and music_path.exists():
            cmd.extend(["-i", str(voice_mp3), "-stream_loop", "-1", "-i", str(music_path)])
            filter_complex = (
                f"[0:v]ass='{ass_escaped}'[v];"
                f"[1:a]volume=1.0[va];"
                f"[2:a]volume=0.12[ma];"
                f"[va][ma]amix=inputs=2:duration=first:dropout_transition=2[a]"
            )
        elif voice_mp3 and voice_mp3.exists():
            cmd.extend(["-i", str(voice_mp3)])
            filter_complex = f"[0:v]ass='{ass_escaped}'[v];[1:a]anull[a]"
        elif music_path and music_path.exists():
            cmd.extend(["-stream_loop", "-1", "-i", str(music_path)])
            filter_complex = f"[0:v]ass='{ass_escaped}'[v];[1:a]volume=0.85[a]"
        else:
            cmd.extend(["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"])
            filter_complex = f"[0:v]ass='{ass_escaped}'[v];[1:a]anull[a]"

        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-t", f"{target_dur:.2f}",
            "-movflags", "+faststart", str(out_mp4),
        ])
        subprocess.run(cmd, check=True)
    return out_mp4


def _build_drive_service(sa_json_str: str):
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    info = json.loads(sa_json_str)
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/drive"]
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


SUBFOLDER_ALIASES: dict[str, tuple[str, ...]] = {
    "anime": ("anime", "kasujin"),
    "su3yaki": ("su3yaki", "su3yakii"),
    "props": ("170", "prop", "props", "kasuga"),
    "buildings_45": ("45", "buildinig", "building", "apartment", "kasuga"),
    "buildings_50": ("50", "abandoned", "kasuga"),
    "interior": ("interior", "interiors", "kasuga"),
    "japanese": ("japanese", "japan", "kasuga"),
}


def _match_drive_subfolder(subfolders: list[dict[str, Any]], product_key: str) -> str:
    """Fuzzy-match Drive subfolder names like '45+ Buildinigs' or '170+ Prop Pack'."""
    aliases = SUBFOLDER_ALIASES.get(product_key, (product_key,))
    for alias in aliases:
        for f in subfolders:
            fname = str(f.get("name") or "").strip().lower()
            if alias in fname:
                return str(f["id"])
    return ""


def _decode_itch_ext(url: str) -> str:
    token = url.rsplit("/", 1)[-1].split("?")[0]
    try:
        padded = token + "=" * (-len(token) % 4)
        decoded = base64.b64decode(padded).decode("utf-8", errors="ignore").lower()
        for ext in (".gif", ".png", ".jpg", ".jpeg", ".webp"):
            if decoded.endswith(ext):
                return ext
    except Exception:
        pass
    return ".jpg"


def _fetch_itch_media(itch_url: str, dest_dir: Path, max_items: int = 8) -> list[Path]:
    """Download showcase GIFs and screenshots directly from a public itch.io pack page."""
    if not itch_url:
        return []
    try:
        req = urllib.request.Request(itch_url, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
    except Exception:
        return []
    # Stop before "related/more games" sections if present, without cutting off /s/ sale grids
    main_html = re.split(r'class=["\'][^"\']*(?:related_games|more_games)', html, maxsplit=1)[0]
    raw_urls = list(dict.fromkeys(re.findall(r"https://img\.itch\.zone/[a-zA-Z0-9_./%-]+", main_html)))
    gifs = [u for u in raw_urls if _decode_itch_ext(u) == ".gif"]
    imgs = [u for u in raw_urls if _decode_itch_ext(u) in {".png", ".jpg", ".jpeg", ".webp"}]
    random.shuffle(gifs)
    random.shuffle(imgs)
    chosen = gifs[:5] + imgs[: max(0, max_items - min(5, len(gifs)))]
    paths: list[Path] = []
    for idx, url in enumerate(chosen[:max_items]):
        ext = _decode_itch_ext(url)
        out = dest_dir / f"itch_{idx:02d}{ext}"
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(r, timeout=15).read()
            if len(data) >= 12_000:  # skip tiny icons/avatars
                out.write_bytes(data)
                paths.append(out)
        except Exception:
            continue
    return paths


def _list_public_drive_folder(folder_id: str) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """List (subfolders, files) of a public-link Google Drive folder via embeddedfolderview."""
    url = f"https://drive.google.com/embeddedfolderview?id={folder_id}"
    try:
        html = urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15
        ).read().decode("utf-8", errors="ignore")
    except Exception:
        return [], []
    folders: list[dict[str, str]] = []
    files: list[dict[str, str]] = []
    for fid, title in re.findall(
        r'folders/([a-zA-Z0-9_-]{20,})[^"]*"[^>]*>.*?flip-entry-title">([^<]+)<', html, re.S
    ):
        folders.append({"id": fid, "name": title.strip()})
    for fid, title in re.findall(
        r'file/d/([a-zA-Z0-9_-]{20,})/view[^"]*"[^>]*>.*?flip-entry-title">([^<]+)<', html, re.S
    ):
        files.append({"id": fid, "name": title.strip()})
    return folders, files


def _collect_public_drive_files(
    folder_id: str,
    max_depth: int = 2,
    skip_keywords: tuple[str, ...] = ("reaction", "old screen"),
) -> list[dict[str, str]]:
    """Recursively collect all files inside a public-link Drive folder and its subfolders."""
    subfolders, files = _list_public_drive_folder(folder_id)
    collected = list(files)
    if max_depth > 0:
        for sf in subfolders:
            lname = sf["name"].lower()
            if skip_keywords and any(k in lname for k in skip_keywords):
                continue
            collected.extend(
                _collect_public_drive_files(sf["id"], max_depth=max_depth - 1, skip_keywords=skip_keywords)
            )
    return collected


def _download_public_reaction_clips(
    root_folder_id: str,
    dest_dir: Path,
    max_clips: int = 3,
) -> list[Path]:
    """Download curated reaction/meme GIFs or clips from Drive (never external scraping)."""
    top_folders, _ = _list_public_drive_folder(root_folder_id)
    all_folders = list(top_folders)
    for tf in top_folders:
        sub_f, _ = _list_public_drive_folder(tf["id"])
        all_folders.extend(sub_f)
    reaction_folders = [f for f in all_folders if "reaction" in f["name"].lower()]
    if not reaction_folders:
        return []
    files: list[dict[str, str]] = []
    for rf in reaction_folders:
        _, rfiles = _list_public_drive_folder(rf["id"])
        files.extend(rfiles)
    valid_exts = {".mp4", ".mov", ".webm", ".mkv", ".gif", ".png", ".jpg", ".jpeg", ".webp"}
    media_files = [f for f in files if Path(f["name"]).suffix.lower() in valid_exts]
    random.shuffle(media_files)
    paths: list[Path] = []
    for item in media_files[:max_clips]:
        out = dest_dir / f"react_{item['name']}"
        dl_url = f"https://drive.google.com/uc?export=download&id={item['id']}"
        try:
            data = urllib.request.urlopen(
                urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30
            ).read()
            if len(data) >= 12_000:
                out.write_bytes(data)
                paths.append(out)
        except Exception:
            continue
    return paths


def _download_public_drive_clips(
    root_folder_id: str,
    product_key: str,
    dest_dir: Path,
    max_clips: int = 8,
) -> list[Path]:
    """Download bundle-specific clips/GIFs/images from a public-link Drive folder tree."""
    top_folders, _ = _list_public_drive_folder(root_folder_id)
    all_folders = list(top_folders)
    for tf in top_folders:
        sub_f, _ = _list_public_drive_folder(tf["id"])
        all_folders.extend(sub_f)
    target_folder = _match_drive_subfolder(all_folders, product_key)
    if not target_folder:
        return []
    files = _collect_public_drive_files(target_folder, max_depth=2)
    valid_exts = {".mp4", ".mov", ".webm", ".mkv", ".gif", ".png", ".jpg", ".jpeg", ".webp"}
    media_files = [f for f in files if Path(f["name"]).suffix.lower() in valid_exts]
    random.shuffle(media_files)
    paths: list[Path] = []
    for item in media_files[:max_clips]:
        out = dest_dir / item["name"]
        dl_url = f"https://drive.google.com/uc?export=download&id={item['id']}"
        try:
            data = urllib.request.urlopen(
                urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30
            ).read()
            if len(data) >= 12_000:
                out.write_bytes(data)
                paths.append(out)
        except Exception:
            continue
    return paths


def _download_drive_clips(
    drive: Any,
    root_folder_id: str,
    product_key: str,
    dest_dir: Path,
    max_clips: int = 8,
) -> list[Path]:
    from googleapiclient.http import MediaIoBaseDownload

    q_folders = (
        f"'{root_folder_id}' in parents "
        f"and mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    subfolders = drive.files().list(q=q_folders, pageSize=50, fields="files(id,name)").execute().get("files", [])
    target_folder = _match_drive_subfolder(subfolders, product_key)
    if not target_folder:
        return []

    q_media = (
        f"'{target_folder}' in parents and "
        f"(mimeType contains 'video/' or mimeType contains 'image/') and trashed=false"
    )
    files = drive.files().list(q=q_media, pageSize=50, fields="files(id,name)").execute().get("files", [])

    random.shuffle(files)
    paths: list[Path] = []
    for item in files[:max_clips]:
        out = dest_dir / item["name"]
        req = drive.files().get_media(fileId=item["id"])
        with out.open("wb") as fp:
            dl = MediaIoBaseDownload(fp, req)
            done = False
            while not done:
                _, done = dl.next_chunk()
        paths.append(out)
    return paths


def _download_drive_reaction_clips(
    drive: Any,
    root_folder_id: str,
    dest_dir: Path,
    max_clips: int = 3,
) -> list[Path]:
    from googleapiclient.http import MediaIoBaseDownload

    q_folders = (
        f"'{root_folder_id}' in parents "
        f"and mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    subfolders = drive.files().list(q=q_folders, pageSize=50, fields="files(id,name)").execute().get("files", [])
    r_folder = next((str(f["id"]) for f in subfolders if "reaction" in str(f.get("name") or "").lower()), "")
    if not r_folder:
        return []
    q_media = (
        f"'{r_folder}' in parents and "
        f"(mimeType contains 'video/' or mimeType contains 'image/') and trashed=false"
    )
    files = drive.files().list(q=q_media, pageSize=30, fields="files(id,name)").execute().get("files", [])
    random.shuffle(files)
    paths: list[Path] = []
    for item in files[:max_clips]:
        out = dest_dir / f"react_{item['name']}"
        req = drive.files().get_media(fileId=item["id"])
        with out.open("wb") as fp:
            dl = MediaIoBaseDownload(fp, req)
            done = False
            while not done:
                _, done = dl.next_chunk()
        paths.append(out)
    return paths


def _sync_scene_durations_to_voice(
    scenes: list[dict[str, Any]],
    total_voice_dur: float,
    cta_tail_sec: float = 1.3,
) -> list[dict[str, Any]]:
    """Sync scene lengths to exact word distribution across spoken audio + CTA hold."""
    if not scenes:
        return scenes
    word_counts = [max(3, len(str(sc.get("narration") or "").split())) for sc in scenes]
    total_words = float(sum(word_counts))
    synced: list[dict[str, Any]] = []
    for idx, (sc, wc) in enumerate(zip(scenes, word_counts)):
        copy_sc = dict(sc)
        dur = round((wc / total_words) * total_voice_dur, 2)
        if idx == len(scenes) - 1:
            dur = round(dur + cta_tail_sec, 2)
        copy_sc["duration_sec"] = max(1.5, dur)
        synced.append(copy_sc)
    return synced


def _download_random_music(drive: Any, music_folder_id: str, dest_dir: Path) -> Path | None:
    from googleapiclient.http import MediaIoBaseDownload

    if not music_folder_id:
        return None
    q = f"'{music_folder_id}' in parents and mimeType contains 'audio/' and trashed=false"
    files = drive.files().list(q=q, pageSize=30, fields="files(id,name)").execute().get("files", [])
    if not files:
        return None
    chosen = random.choice(files)
    out = dest_dir / chosen["name"]
    req = drive.files().get_media(fileId=chosen["id"])
    with out.open("wb") as fp:
        dl = MediaIoBaseDownload(fp, req)
        done = False
        while not done:
            _, done = dl.next_chunk()
    return out


KINETIC_COPY: dict[str, dict[str, Any]] = {
    "anime": {
        "svgType": "crash",
        "beat1Text": "STILL RIGGING FROM SCRATCH?",
        "beat2Text": "40 HOURS. ZERO PROGRESS.",
        "beat3Text": "BROKEN WEIGHTS AGAIN",
        "beat4Text": "150+ READY FOR BLENDER & UNITY",
    },
    "props": {
        "svgType": "clock",
        "beat1Text": "EMPTY GAME MAP?",
        "beat2Text": "30 HOURS FOR 5 PROPS?",
        "beat3Text": "DEADLINE IS TOMORROW",
        "beat4Text": "170+ FBX PROPS • ANY 3D APP",
    },
    "buildings_50": {
        "svgType": "clock",
        "beat1Text": "STILL MODELING STREETS?",
        "beat2Text": "EMPTY MAP = BORING GAME",
        "beat3Text": "MONTHS OF WORK WASTED",
        "beat4Text": "50+ BUILDINGS • ANY 3D APP",
    },
    "buildings_45": {
        "svgType": "ghosted",
        "beat1Text": "NEED A FULL TOWN FAST?",
        "beat2Text": "CUSTOM ART COSTS TOO MUCH",
        "beat3Text": "OR GET GHOSTED",
        "beat4Text": "45+ BUILDINGS • ANY 3D APP",
    },
    "japanese": {
        "svgType": "clock",
        "beat1Text": "DAYS ON ONE ROOFTOP?",
        "beat2Text": "STILL NOT EVEN HALF DONE",
        "beat3Text": "STOP WASTING WEEKS",
        "beat4Text": "30+ JAPANESE HOUSES • ANY 3D APP",
    },
    "interior": {
        "svgType": "crash",
        "beat1Text": "STUCK ON INDOOR ROOMS?",
        "beat2Text": "WALLS AND HALLS TAKE FOREVER",
        "beat3Text": "START ACTUALLY CODING",
        "beat4Text": "SNAP ROOMS IN MINUTES",
    },
    "su3yaki": {
        "svgType": "crash",
        "beat1Text": "30 SHADER NODES FOR PS1?",
        "beat2Text": "JUST TO LOOK LIKE A POTATO",
        "beat3Text": "ONE CLICK INSTEAD",
        "beat4Text": "1-CLICK PS1 RENDERER",
    },
}


def _generate_ambient_beat_mp3(out_mp3: Path, duration: float = 16.0) -> Path:
    """Synthesize a clean, warm low-passed synth chord pulse as fallback background music."""
    expr = (
        "0.22*sin(2*PI*110*t)*(0.5+0.5*sin(2*PI*2*t))"
        "+0.15*sin(2*PI*164.81*t)"
        "+0.12*sin(2*PI*220*t)"
        "+0.10*sin(2*PI*277.18*t)"
    )
    fade_out_st = max(1.0, duration - 1.5)
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"aevalsrc={expr}:s=44100:d={duration:.1f}",
            "-af", f"lowpass=f=650,afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_st:.1f}:d=1.5",
            "-c:a", "libmp3lame", "-b:a", "128k", str(out_mp3),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_mp3


def estimate_word_timings(text: str, total_duration: float) -> list[dict[str, Any]]:
    """Build syllable-weighted word timings across the natural spoken audio duration."""
    words = [w.strip() for w in text.split() if w.strip()]
    if not words:
        return []
    weights = [max(1, len(re.findall(r"[aeiouy]+", w, re.I))) + (0.6 if w[-1] in ".!?" else 0.0) for w in words]
    total_w = float(sum(weights))
    cur = 0.05
    usable = max(1.0, total_duration - 0.12)
    timings: list[dict[str, Any]] = []
    for w, wt in zip(words, weights):
        dur = (wt / total_w) * usable
        timings.append({"word": w, "start": round(cur, 3), "end": round(cur + dur, 3)})
        cur += dur
    return timings


def render_video_remotion(
    clip_paths: list[Path],
    product_key: str,
    cta_keyword: str,
    out_mp4: Path,
    music_path: Path | None = None,
    voice_mp3: Path | None = None,
    duration_sec: float = 14.0,
    reaction_paths: list[Path] | None = None,
    captions: list[dict[str, Any]] | None = None,
    layout_style: str = "",
    scenes: list[dict[str, Any]] | None = None,
) -> Path:
    """Render 1080x1920 multi-method Studio Reel (2D Character, Three.js, PSX, GIFs, Product) via Remotion."""
    remotion_dir = BASE_DIR / "remotion"
    public_dir = remotion_dir / "public"
    if public_dir.exists():
        shutil.rmtree(public_dir, ignore_errors=True)
    public_dir.mkdir(parents=True, exist_ok=True)

    ensure_visual_asset_library()
    staged_clips: list[str] = []
    for idx, src in enumerate(clip_paths[:8]):
        norm = normalize_gif_to_mp4(src)
        dest_name = f"clip_{idx:02d}{norm.suffix.lower()}"
        shutil.copy2(norm, public_dir / dest_name)
        staged_clips.append(dest_name)

    staged_reactions: list[str] = []
    for idx, src in enumerate((reaction_paths or [])[:4]):
        norm = normalize_gif_to_mp4(src)
        dest_name = f"react_{idx:02d}{norm.suffix.lower()}"
        shutil.copy2(norm, public_dir / dest_name)
        staged_reactions.append(dest_name)

    for sp_name in ("dev_chibi_sheet.png", "psx_phantom_sheet.png"):
        sp_path = SPRITES_DIR / sp_name
        if sp_path.exists():
            shutil.copy2(sp_path, public_dir / sp_name)

    staged_logos: list[str] = []
    if product_key == "anime":
        assets_dir = BASE_DIR / "assets"
        for fname in ("blender_logo.png", "unity_logo.png"):
            src_logo = assets_dir / fname
            if src_logo.exists():
                shutil.copy2(src_logo, public_dir / fname)
                staged_logos.append(fname)

    music_name = ""
    if music_path and music_path.exists():
        music_name = f"music{music_path.suffix.lower()}"
        shutil.copy2(music_path, public_dir / music_name)

    voice_name = ""
    if voice_mp3 and voice_mp3.exists():
        voice_name = f"voice{voice_mp3.suffix.lower()}"
        shutil.copy2(voice_mp3, public_dir / voice_name)

    def _stage_intent_sfx(intent: str, out_stem: str) -> str:
        picked = select_sfx_for_intent(intent, allow_legacy=False)
        if not picked:
            return ""
        rel = str(picked.get("path") or "").replace("ad_studio/", "", 1)
        src_p = BASE_DIR / rel
        if src_p.is_file():
            dest_n = f"{out_stem}{src_p.suffix.lower()}"
            shutil.copy2(src_p, public_dir / dest_n)
            return dest_n
        return ""

    sfx_hook_name = _stage_intent_sfx("sub_hit", "sfx_hook")
    sfx_reveal_name = _stage_intent_sfx("modern_reveal_drop", "sfx_reveal")
    sfx_cta_name = _stage_intent_sfx("clean_pop_confirm", "sfx_cta")

    is_psx_prod = product_key in {"props", "buildings_50", "buildings_45", "interior", "japanese", "su3yaki"}
    remotion_scenes: list[dict[str, Any]] = []
    if scenes:
        router: ModelRouter | None = None
        for s_idx, sc in enumerate(scenes):
            sc_sfx_intent = str(((sc.get("audio_plan") or {}).get("sfx_intent")) or "whoosh_clean")
            sc_sfx_name = _stage_intent_sfx(sc_sfx_intent, f"sc_sfx_{s_idx:02d}")
            v_method = str(sc.get("visual_method") or "motion_vfx_editorial")
            clip_ref = ""
            continuity_clips: list[dict[str, Any]] = []
            if v_method == "continuity_sequence":
                cont_res = run_automated_scene_workflow(
                    narration=str(sc.get("narration") or sc.get("visual_concept") or ""),
                    work_dir=public_dir / f"cont_work_{s_idx:02d}",
                    setting=str(sc.get("background_environment") or ""),
                    protagonist=str(sc.get("characters_and_objects") or ""),
                    target_duration_sec=float(sc.get("duration_sec") or 6.0),
                    explicit_shots=sc.get("explicit_shots"),
                    allow_network=(os.getenv("CONTINUITY_OFFLINE", "").strip() != "1"),
                )
                cq = inspect_continuity_quality(cont_res)
                print(
                    f"  [continuity_sequence:{s_idx+1}] score={cq['continuity_score']} "
                    f"coverage={cq['coverage_ratio']} passed={cq['continuity_passed']} "
                    f"missing={len(cq['missing_coverage'])}"
                )
                for ed in (cont_res.get("edited_shots") or []):
                    print(
                        f"    shot#{ed['shot_index']} [{ed['shot_type']}] status={ed['coverage_status']} "
                        f"src={ed.get('source')} hflip={ed.get('hflip_applied')} score={ed.get('continuity_score')}"
                    )
                for c_idx, ed in enumerate(cont_res.get("edited_shots") or []):
                    src_ed = Path(str(ed["clip_path"]))
                    if src_ed.exists():
                        dest_c = f"cont_{s_idx:02d}_{c_idx:02d}{src_ed.suffix.lower()}"
                        shutil.copy2(src_ed, public_dir / dest_c)
                        continuity_clips.append({
                            "clipFile": dest_c,
                            "durationSec": float(ed.get("duration_sec") or 1.8),
                            "shotType": str(ed.get("shot_type") or ""),
                        })
            elif v_method in {"ai_scene_frame", "ai_generated_visual", "parallax_25d"}:
                if router is None:
                    router = ModelRouter()
                visual_desc = str(sc.get("visual_concept") or sc.get("narration") or product_key).strip()
                gen_prompt = f"Stylized cinematic 9:16 vertical frame, bold dramatic lighting, {visual_desc}"
                generated_path, gen_src = router.generate_image(
                    gen_prompt,
                    public_dir / f"ai_frame_{s_idx:02d}.jpg",
                    width=720,
                    height=1280,
                    seed=100 + s_idx * 17,
                )
                if gen_src == "local/procedural_svg":
                    ov_hits = search_openverse_images(visual_desc[:60], limit=2)
                    for hit in ov_hits:
                        dl = download_verified_media(hit["url"], public_dir / f"ov_bg_{s_idx:02d}{hit.get('format', '.jpg')}")
                        if dl:
                            generated_path, gen_src = dl, "openverse/commercial"
                            break
                print(f"  [{v_method}:{s_idx+1}] visual via {gen_src} -> {generated_path.name}")
                clip_ref = generated_path.name
            elif v_method in {"reaction_actor", "reaction_clip_mp4"} and staged_reactions:
                clip_ref = staged_reactions[s_idx % len(staged_reactions)]
            elif staged_clips:
                clip_ref = staged_clips[s_idx % len(staged_clips)]

            sprite_file = str(
                sc.get("sprite_sheet_file")
                or ("psx_phantom_sheet.png" if is_psx_prod else "dev_chibi_sheet.png")
            )
            headline = str(sc.get("on_screen_text") or "").strip()
            remotion_scenes.append({
                "stage": sc.get("stage", f"beat_{s_idx+1}"),
                "durationSec": float(sc.get("duration_sec") or 2.2),
                "visualMethod": v_method,
                "threeVariant": str(sc.get("three_variant") or ("psx_alley" if is_psx_prod else "prop_turntable")),
                "vfxMode": str(sc.get("vfx_mode") or "clean"),
                "spriteSheetFile": sprite_file,
                "emotion": str(sc.get("reaction_emotion") or "confusion"),
                "label": headline[:36],
                "clipFile": clip_ref,
                "continuityClips": continuity_clips,
                "sfxFile": sc_sfx_name,
            })

    copy_cfg = KINETIC_COPY.get(product_key, KINETIC_COPY["anime"])
    if layout_style and layout_style != "storyboard_director":
        chosen_style = layout_style
    elif remotion_scenes:
        chosen_style = "storyboard_director"
    else:
        chosen_style = random.choice(KASUGA_RETRO_STYLES if product_key != "anime" else DEFAULT_STYLES)
    props = {
        "productClips": staged_clips,
        "reactionClips": staged_reactions,
        "layoutStyle": chosen_style,
        "scenes": remotion_scenes,
        "svgType": copy_cfg.get("svgType", "crash"),
        "captions": captions or [],
        "hookLine": copy_cfg.get("beat4Text", ""),
        "ctaKeyword": cta_keyword,
        "urgencyText": "",
        "logoFiles": staged_logos,
        "musicFile": music_name,
        "voiceFile": voice_name,
        "sfxHook": sfx_hook_name,
        "sfxReveal": sfx_reveal_name,
        "sfxCta": sfx_cta_name,
        "durationSec": min(duration_sec, 9.0) if chosen_style == "fast_montage" else duration_sec,
        "variantSeed": random.randint(0, 999),
    }
    props_file = public_dir / "props.json"
    props_file.write_text(json.dumps(props), encoding="utf-8")

    npx_bin = "npx.cmd" if os.name == "nt" else "npx"
    cmd = [
        npx_bin, "remotion", "render", "src/index.ts", "AdReel",
        str(out_mp4.resolve()), f"--props={props_file.resolve()}", "--gl=angle",
    ]
    browser_exe = os.getenv("REMOTION_BROWSER_EXECUTABLE", "").strip()
    if browser_exe:
        cmd.append(f"--browser-executable={browser_exe}")
    subprocess.run(cmd, cwd=str(remotion_dir), check=True)
    shutil.rmtree(public_dir, ignore_errors=True)
    return out_mp4


def _fetch_context_gifs(queries: list[str], out_dir: Path) -> list[Path]:
    """Fetch per-beat animated reaction clips only from active curated APIs when configured (no Tenor)."""
    giphy_key = os.getenv("GIPHY_API_KEY", "").strip()
    if not giphy_key:
        return []
    out: list[Path] = []
    for idx, q in enumerate(queries[:3]):
        q_enc = urllib.parse.quote_plus(q)
        media_url = ""
        ext = ".mp4"
        try:
            api_url = f"https://api.giphy.com/v1/gifs/search?api_key={giphy_key}&q={q_enc}&limit=5&rating=pg-13"
            data = json.loads(urllib.request.urlopen(api_url, timeout=10).read().decode("utf-8"))
            items = data.get("data") or []
            if items:
                pick = random.choice(items[:3])
                orig = (pick.get("images") or {}).get("original") or {}
                media_url = str(orig.get("mp4") or orig.get("url") or "").strip()
                ext = ".mp4" if orig.get("mp4") else ".gif"
            if media_url:
                dest = out_dir / f"ctx_gif_{idx}{ext}"
                req = urllib.request.Request(media_url, headers={"User-Agent": "Mozilla/5.0"})
                dest.write_bytes(urllib.request.urlopen(req, timeout=15).read())
                if dest.exists() and dest.stat().st_size > 2000:
                    out.append(dest)
        except Exception:
            continue
    return out


def _get_or_create_drive_subfolder(drive: Any, parent_id: str, name: str) -> str:
    q = f"'{parent_id}' in parents and name = '{name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    res = drive.files().list(q=q, fields="files(id)", pageSize=1).execute()
    files = res.get("files") or []
    if files:
        return str(files[0]["id"])
    created = drive.files().create(
        body={"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]},
        fields="id",
    ).execute()
    return str(created.get("id") or parent_id)


def _upload_to_drive(drive: Any, folder_id: str, file_path: Path, mime_type: str) -> str:
    from googleapiclient.http import MediaFileUpload

    meta = {"name": file_path.name, "parents": [folder_id]}
    media = MediaFileUpload(str(file_path), mimetype=mime_type, resumable=True)
    created = drive.files().create(body=meta, media_body=media, fields="id").execute()
    return str(created.get("id") or "")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate marketing ad Reels for all product bundles.")
    parser.add_argument("--product", default="all", help="Product key or 'all'")
    parser.add_argument("--voice", default="", help="Optional edge-tts voice name")
    parser.add_argument("--clips-dir", default="", help="Optional local folder of raw video clips")
    parser.add_argument("--music-path", default="", help="Optional local background music file")
    parser.add_argument("--out-dir", default="out_ads", help="Output directory for rendered MP4s")
    parser.add_argument("--dry-run", action="store_true", help="Skip Google Drive upload")
    parser.add_argument("--no-voice", action="store_true", help="Skip voiceover (visual + captions + music only)")
    parser.add_argument("--renderer", default="auto", choices=["auto", "remotion", "ffmpeg"])
    parser.add_argument("--account", default="", help="Optional account slug so each account gets a unique file")
    parser.add_argument("--storyboard", default="", help="Optional path to a validated story_engine storyboard JSON (render-only)")
    args = parser.parse_args()

    products = load_products()
    if args.product == "all":
        keys = ["anime", "props", "buildings_50", "buildings_45", "japanese", "interior", "su3yaki"]
    elif args.product == "priority":
        keys = ["anime", "props", "buildings_50", "buildings_45", "japanese"]
    else:
        keys = [args.product]
    for k in keys:
        if k not in products:
            raise SystemExit(f"Unknown product '{k}'. Valid keys: {', '.join(products)}")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    sa_json = os.getenv("GDRIVE_SA_JSON", "").strip()
    raw_folder = os.getenv("RAW_CLIPS_FOLDER_ID", "").strip()
    music_folder = os.getenv("MUSIC_FOLDER_ID", "").strip()
    out_folder = os.getenv("OUTPUT_DRIVE_FOLDER_ID", "").strip()

    drive = _build_drive_service(sa_json) if (sa_json and not args.clips_dir) else None
    ad_brain = load_ad_brain()
    trends = fetch_live_trends()
    if trends:
        print(f"[ad_studio] Live trends loaded ({len(trends)}): {trends[0]}")
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    supplied_story: dict[str, Any] | None = None
    if args.storyboard:
        raw_sb = json.loads(Path(args.storyboard).read_text(encoding="utf-8"))
        supplied_story = raw_sb[0] if isinstance(raw_sb, list) else raw_sb
        if supplied_story and supplied_story.get("product") in products:
            keys = [str(supplied_story["product"])]

    for pkey in keys:
        pcfg = products[pkey]
        angle = pick_winning_angle(ad_brain)
        scene_list: list[dict[str, Any]] | None = None
        if supplied_story:
            supplied_story = enrich_scene_blueprint(dict(supplied_story), pkey)
            layout_style = str(supplied_story.get("layout_style") or "storyboard_director")
            scene_list = list(supplied_story.get("scenes") or [])
            beats = supplied_story.get("beats") or []
            script = str(supplied_story.get("full_script") or " ".join(str(b.get("narration") or "").strip() for b in beats)).strip()
            gif_queries = [str(b.get("reaction_emotion") or "confusion") for b in beats[:3]]
            script_src = "storyboard_json"
        else:
            style_candidates = KASUGA_RETRO_STYLES if pkey != "anime" else DEFAULT_STYLES
            layout_style = pick_winning_style(ad_brain, candidates=style_candidates)
            script, gif_queries, script_src = generate_ad_story(
                pkey, pcfg, angle=angle, gemini_api_key=gemini_key, trends=trends, brain=ad_brain,
            )
        voice = args.voice.strip() or random.choice(VOICES)
        record_used_script(ad_brain, script)
        save_ad_brain(ad_brain)
        print(f"[ad_studio:{pkey}] style={layout_style} angle={angle} voice={voice} src={script_src}\n  gif_queries: {gif_queries}\n  script: {script}")

        with tempfile.TemporaryDirectory() as work_dir:
            wdir = Path(work_dir)
            reaction_clips: list[Path] = _fetch_context_gifs(gif_queries, wdir)
            if args.clips_dir:
                cdir = Path(args.clips_dir)
                sub = cdir / pcfg.get("subfolder", "")
                search_dir = sub if sub.is_dir() else cdir
                clips = [
                    p for p in search_dir.iterdir()
                    if p.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv", ".gif", ".png", ".jpg", ".jpeg", ".webp"}
                ]
            else:
                if drive and raw_folder:
                    clips = _download_drive_clips(drive, raw_folder, pkey, wdir)
                    if len(reaction_clips) < 3:
                        reaction_clips.extend(_download_drive_reaction_clips(drive, raw_folder, wdir))
                elif raw_folder:
                    clips = _download_public_drive_clips(raw_folder, pkey, wdir)
                else:
                    clips = []
                if raw_folder and len(reaction_clips) < 3:
                    reaction_clips.extend(_download_public_reaction_clips(raw_folder, wdir))
                if len(clips) < 4:
                    clips.extend(_fetch_itch_media(str(pcfg.get("itch_url") or ""), wdir))

            acc_slug = re.sub(r"[^a-z0-9]+", "_", args.account.strip().lower()).strip("_")
            stem = f"{pkey}_{acc_slug}_{ts}" if acc_slug else f"{pkey}_{ts}"
            mp3_path = wdir / f"{pkey}.mp3"
            ass_path = wdir / f"{pkey}.ass"
            out_mp4 = out_dir / f"{stem}.mp4"
            meta_json = out_dir / f"{stem}.json"

            has_continuity = any(str(s.get("visual_method") or "") == "continuity_sequence" for s in (scene_list or []))
            if not clips and not has_continuity:
                print(f"[ad_studio:{pkey}] No raw clips found (set --clips-dir or RAW_CLIPS_FOLDER_ID); skipping render.")
                meta_json.write_text(json.dumps({
                    "product": pkey, "angle": angle, "voice": voice, "script": script, "rendered": False,
                }, indent=2), encoding="utf-8")
                continue

            if args.no_voice or layout_style == "fast_montage":
                dur = round(random.uniform(7.5, 9.0), 2) if layout_style == "fast_montage" else 12.0
                timings = [] if layout_style == "fast_montage" else estimate_word_timings(script, dur)
                voice_input = None
            else:
                timings = []
                used_kokoro = synthesize_kokoro_tts(script, mp3_path)
                if not used_kokoro:
                    timings = synthesize_voice_and_timings(script, voice, mp3_path)
                dur = _probe_duration(mp3_path)
                if not timings:
                    timings = estimate_word_timings(script, dur)
                voice_input = master_voice_audio(mp3_path, wdir / f"{pkey}_master.mp3")

            total_video_dur = dur + (1.3 if voice_input else 0.0)
            if scene_list:
                scene_list = _sync_scene_durations_to_voice(scene_list, dur, cta_tail_sec=(1.3 if voice_input else 0.0))

            music_meta: dict[str, Any] = {"approved": True, "commercial_rights": "synthesized_fallback"}
            music_file = Path(args.music_path) if args.music_path else (
                _download_random_music(drive, music_folder, wdir) if (drive and music_folder) else None
            )
            if not music_file:
                music_env_dir = os.getenv("MUSIC_DIR", "").strip()
                m_dirs = ([Path(music_env_dir)] if music_env_dir else []) + [BASE_DIR / "music"]
                music_file, music_meta = select_approved_local_music(m_dirs, style=layout_style)
            if not music_file:
                music_file = _generate_ambient_beat_mp3(wdir / "ambient_fallback.mp3", max(8.0, total_video_dur + 0.5))
            if music_file and music_file.exists():
                music_file = master_background_music(music_file, wdir / "music_master.mp3", total_video_dur, duck_for_voice=bool(voice_input))

            use_remotion = (
                args.renderer == "remotion"
                or (args.renderer == "auto" and (BASE_DIR / "remotion" / "node_modules").is_dir())
            )
            if use_remotion:
                render_video_remotion(
                    clips, pkey, pcfg["cta_keyword"], out_mp4,
                    music_path=music_file, voice_mp3=voice_input, duration_sec=total_video_dur,
                    reaction_paths=reaction_clips, captions=timings, layout_style=layout_style,
                    scenes=scene_list,
                )
            else:
                build_ass_subtitles(timings, script, dur, ass_path, cta_keyword=pcfg["cta_keyword"])
                render_video_ffmpeg(clips, voice_input, ass_path, out_mp4, music_path=music_file, fixed_duration=total_video_dur)

            qc_report = evaluate_video_quality(out_mp4, storyboard=supplied_story, use_vision_model=False)
            meta_json.write_text(json.dumps({
                "product": pkey,
                "cta_keyword": pcfg["cta_keyword"],
                "angle": angle,
                "layout_style": layout_style,
                "voice": voice,
                "script_source": script_src,
                "script": script,
                "duration_sec": round(dur, 2),
                "music_meta": music_meta,
                "quality_critic": qc_report,
                "approved_for_publishing": qc_report.get("approved_for_publishing", True),
                "rendered": True,
            }, indent=2), encoding="utf-8")
            print(f"[ad_studio:{pkey}] Rendered -> {out_mp4} | QC approved={qc_report.get('approved_for_publishing')}")

            if drive and out_folder:
                try:
                    target_folder = (
                        _get_or_create_drive_subfolder(drive, out_folder, "dry_run")
                        if args.dry_run
                        else out_folder
                    )
                    fid = _upload_to_drive(drive, target_folder, out_mp4, "video/mp4")
                    print(f"[ad_studio:{pkey}] Uploaded to Drive ({'dry_run' if args.dry_run else 'live'}) -> {fid}")
                except Exception as exc:
                    print(f"[ad_studio:{pkey}] Drive upload skipped/failed (still saved as artifact): {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
