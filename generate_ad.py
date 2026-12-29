"""Cloud Ad Studio: AI Script + Edge-TTS Voiceover + FFmpeg Reels Editor ($0 Stack)."""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import random
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
PRODUCTS_PATH = BASE_DIR / "products.json"

VOICES = (
    "en-US-AndrewNeural",
    "en-US-GuyNeural",
    "en-US-AriaNeural",
    "en-US-JennyNeural",
    "en-GB-RyanNeural",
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
        "Thirty hours modeling crates, barrels, and street signs—or 170 plus game-ready props dropped into your scene tonight. Solo devs using AI are shipping games in days now, so stop falling behind on filler props. Comment PROPS to get the link.",
        "Every week you spend modeling props from scratch is a week someone else ships ahead of you. Grab 170 plus game-ready props and drop them straight into Blender, Unity, or Godot. Comment PROPS for the link.",
    ],
    "su3yaki": [
        "Skip wiring a 30-node shader graph for PS1 graphics. Drop any 3D model or Blender animation into SU3YAKI, adjust dithering and CRT glow, and export in one click. Comment PS1 to get the link.",
    ],
    "anime": [
        "Two weeks building one character, or 150 plus game-ready, animation-ready 3D anime characters in your scene tonight. Solo devs using AI are shipping in days now—grab and drop straight into Blender or Unity. Comment ANIME to get the link.",
        "Your game or animation doesn't wait while you spend 40 hours on one model. Grab 150 plus game-ready, animation-ready 3D anime characters ready for Blender, Unity, and Godot. Comment ANIME for the link.",
    ],
    "buildings_45": [
        "Two weeks blocking out one street, or 45 plus game-ready buildings and apartments dropped into your scene tonight. Don't fall behind in this race—build playable towns in Blender, Unity, or Godot in minutes. Comment 45 to get the link.",
    ],
    "buildings_50": [
        "Months modeling ruined city blocks, or 50 plus game-ready abandoned buildings ready in your horror map tonight. Drop them straight into Unity, Godot, or Blender and ship faster. Comment 50 to get the link.",
    ],
    "interior": [
        "Weeks modeling hallways and office rooms by hand, or Modular Interiors Volume Zero snapped together tonight. Drop game-ready rooms straight into Blender, Unity, or Godot. Comment INTERIOR to get the link.",
    ],
    "japanese": [
        "Days modeling traditional Japanese rooftops by hand, or 30 plus game-ready Japanese houses and apartments dropped into your scene tonight. Ship faster in Blender, Unity, or Godot. Comment JAPANESE to get the link.",
    ],
}


def load_products(path: Path = PRODUCTS_PATH) -> dict[str, dict[str, Any]]:
    """Load product definitions from products.json."""
    return json.loads(path.read_text(encoding="utf-8"))


def _strip_prices(text: str) -> str:
    """Remove any accidental dollar amounts so ads never quote prices."""
    cleaned = re.sub(r"\$\s*\d+(?:\.\d+)?", "", text)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def generate_ad_script(
    product_key: str,
    product_cfg: dict[str, Any],
    angle: str = "pain_point",
    gemini_api_key: str = "",
) -> tuple[str, str]:
    """Return (script_text, source) using Gemini free tier with built-in fallback."""
    name = product_cfg["name"]
    cta_kw = product_cfg["cta_keyword"]
    formats = product_cfg["formats"]
    highlights = "; ".join(product_cfg.get("highlights") or [])

    if gemini_api_key:
        prompt = (
            f"Write ONE punchy 15-to-18 second vertical video ad voiceover script (35-48 words max) "
            f"for indie game devs and 3D animators.\n"
            f"Product: {name}\n"
            f"Compatibility: {formats}\n"
            f"Key facts: {highlights}\n"
            f"Hook angle: {angle}\n"
            f"Rules:\n"
            f"- Market it around: time > money, save time, grab & drop game-ready / animation-ready assets, "
            f"and don't fall behind in this race because AI is already taking over.\n"
            f"- NEVER say 'we rigged' or imply we took someone else's models.\n"
            f"- Do NOT mention any price or dollar amount, no emojis, no hashtags.\n"
            f"- Do NOT use AI clichés like 'game-changer', 'revolutionize', or 'it's not X, it's Y'.\n"
            f"- End with: Comment {cta_kw} to get the link.\n"
            f"- Output ONLY the spoken script text."
        )
        for model in ("gemini-2.5-flash", "gemini-2.0-flash"):
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={gemini_api_key}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.85, "maxOutputTokens": 180},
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
                cand = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                script = _strip_prices(str(cand).replace('"', "").strip())
                if len(script.split()) >= 18 and cta_kw.lower() in script.lower():
                    return script, model
            except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError):
                continue

    pool = FALLBACK_SCRIPTS.get(product_key) or [
        f"Save hours in {formats} with {name}. Comment {cta_kw} and I'll DM you the link."
    ]
    return random.choice(pool), "fallback_template"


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
    """Generate IG-Reels safe-zone ASS subtitles plus a held center-screen CTA."""
    # Safe zone: MarginL=90, MarginR=160 (avoids right-side IG icons), MarginV=560 (above bottom IG caption/audio UI)
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Arial,72,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,"
        "-1,0,0,0,100,100,0,0,1,6,2,2,90,160,560,1\n"
        "Style: CTA,Arial,94,&H0000E5FF,&H00FFFFFF,&H00000000,&HC0000000,"
        "-1,0,0,0,100,100,1,0,3,8,0,5,80,120,0,1\n\n"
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


async def _synthesize_edge_tts_async(text: str, voice: str, mp3_path: Path) -> list[dict[str, Any]]:
    import edge_tts  # imported lazily so unit tests run without edge_tts installed

    communicate = edge_tts.Communicate(text, voice)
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
    voice_mp3: Path,
    ass_path: Path,
    out_mp4: Path,
    music_path: Path | None = None,
) -> Path:
    """Cut fast-paced 9:16 segments from videos/GIFs/images, mix audio, and burn ASS captions."""
    if not clip_paths:
        raise ValueError("No raw media clips available to render ad.")

    voice_dur = _probe_duration(voice_mp3)
    target_dur = voice_dur + 0.5
    seg_len = 1.8

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        segments: list[Path] = []
        elapsed = 0.0
        pool = list(clip_paths)
        random.shuffle(pool)
        idx = 0
        blur_9x16 = (
            "split[bg][fg];"
            "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:2[b];"
            "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[f];"
            "[b][f]overlay=(W-w)/2:(H-h)/2,fps=30,format=yuv420p"
        )
        while elapsed < target_dur:
            src = pool[idx % len(pool)]
            ext = src.suffix.lower()
            take = min(seg_len, max(0.6, target_dur - elapsed))
            seg_file = tmp / f"seg_{idx:03d}.mp4"
            if ext == ".gif":
                cmd_seg = [
                    "ffmpeg", "-y", "-ignore_loop", "0", "-t", f"{take:.2f}", "-i", str(src),
                    "-vf", blur_9x16, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(seg_file),
                ]
            elif ext in {".png", ".jpg", ".jpeg", ".webp"}:
                cmd_seg = [
                    "ffmpeg", "-y", "-loop", "1", "-t", f"{take:.2f}", "-i", str(src),
                    "-vf", blur_9x16, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(seg_file),
                ]
            else:
                src_dur = _probe_duration(src)
                max_start = max(0.0, src_dur - take - 0.1)
                start_at = random.uniform(0.0, max_start) if max_start > 0.2 else 0.0
                cmd_seg = [
                    "ffmpeg", "-y", "-ss", f"{start_at:.2f}", "-t", f"{take:.2f}", "-i", str(src),
                    "-vf", blur_9x16, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(seg_file),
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
        cmd = ["ffmpeg", "-y", "-i", str(video_only), "-i", str(voice_mp3)]
        if music_path and music_path.exists():
            cmd.extend(["-stream_loop", "-1", "-i", str(music_path)])
            filter_complex = (
                f"[0:v]ass='{ass_escaped}'[v];"
                f"[1:a]volume=1.0[va];"
                f"[2:a]volume=0.12[ma];"
                f"[va][ma]amix=inputs=2:duration=first:dropout_transition=2[a]"
            )
        else:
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
    _, files = _list_public_drive_folder(target_folder)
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
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    for pkey in keys:
        pcfg = products[pkey]
        angle = random.choice(ANGLES)
        voice = args.voice.strip() or random.choice(VOICES)
        script, script_src = generate_ad_script(pkey, pcfg, angle=angle, gemini_api_key=gemini_key)
        print(f"[ad_studio:{pkey}] angle={angle} voice={voice} src={script_src}\n  script: {script}")

        with tempfile.TemporaryDirectory() as work_dir:
            wdir = Path(work_dir)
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
                elif raw_folder:
                    clips = _download_public_drive_clips(raw_folder, pkey, wdir)
                else:
                    clips = []
                if len(clips) < 4:
                    clips.extend(_fetch_itch_media(str(pcfg.get("itch_url") or ""), wdir))

            mp3_path = wdir / f"{pkey}.mp3"
            ass_path = wdir / f"{pkey}.ass"
            out_mp4 = out_dir / f"{pkey}_{ts}.mp4"
            meta_json = out_dir / f"{pkey}_{ts}.json"

            if not clips:
                print(f"[ad_studio:{pkey}] No raw clips found (set --clips-dir or RAW_CLIPS_FOLDER_ID); skipping render.")
                meta_json.write_text(json.dumps({
                    "product": pkey, "angle": angle, "voice": voice, "script": script, "rendered": False,
                }, indent=2), encoding="utf-8")
                continue

            timings = synthesize_voice_and_timings(script, voice, mp3_path)
            dur = _probe_duration(mp3_path)
            build_ass_subtitles(timings, script, dur, ass_path, cta_keyword=pcfg["cta_keyword"])

            music_file = Path(args.music_path) if args.music_path else (
                _download_random_music(drive, music_folder, wdir) if (drive and music_folder) else None
            )
            render_video_ffmpeg(clips, mp3_path, ass_path, out_mp4, music_path=music_file)
            meta_json.write_text(json.dumps({
                "product": pkey,
                "cta_keyword": pcfg["cta_keyword"],
                "angle": angle,
                "voice": voice,
                "script_source": script_src,
                "script": script,
                "duration_sec": round(dur, 2),
                "rendered": True,
            }, indent=2), encoding="utf-8")
            print(f"[ad_studio:{pkey}] Rendered -> {out_mp4}")

            if drive and out_folder and not args.dry_run:
                try:
                    fid = _upload_to_drive(drive, out_folder, out_mp4, "video/mp4")
                    print(f"[ad_studio:{pkey}] Uploaded to Drive -> {fid}")
                except Exception as exc:
                    print(f"[ad_studio:{pkey}] Drive upload skipped/failed (still saved as artifact): {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
