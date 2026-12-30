"""Searchable Visual Asset Library, Sprite-Sheet Generator, GIF-to-MP4 Converter, and No-API Open Media Search."""

from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
LIBRARY_PATH = BASE_DIR / "visual_asset_library.json"
ASSETS_DIR = BASE_DIR / "assets"
SPRITES_DIR = ASSETS_DIR / "sprites"
BACKDROPS_DIR = ASSETS_DIR / "backdrops"
NORMALIZED_CACHE_DIR = BASE_DIR / ".cache" / "normalized_mp4"

COMMERCIAL_OK_LICENSES = {"cc0", "cc0-1.0", "pdm", "public domain", "cc-by", "cc-by-4.0", "cc by 4.0", "owned_commercial"}


def _write_rgba_png(path: Path, width: int, height: int, rgba: bytes) -> Path:
    """Write a minimal valid RGBA PNG without external imaging libraries."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw_rows = bytearray()
    stride = width * 4
    for y in range(height):
        raw_rows.append(0)  # filter type 0
        raw_rows.extend(rgba[y * stride : (y + 1) * stride])

    def _chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    png_bytes = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")
    path.write_bytes(png_bytes)
    return path


def generate_sprite_sheet_png(out_path: Path, variant: str = "dev_chibi") -> Path:
    """Generate a crisp 4-frame (512x128) pixel-art sprite sheet for frame-by-frame 2D animation."""
    frames, fw, fh = 4, 128, 128
    width = fw * frames
    buf = bytearray(width * fh * 4)

    def _fill_rect(fx: int, x0: int, y0: int, rw: int, rh: int, rgba: tuple[int, int, int, int]) -> None:
        ox = fx * fw
        for yy in range(max(0, y0), min(fh, y0 + rh)):
            for xx in range(max(0, x0), min(fw, x0 + rw)):
                pos = (yy * width + (ox + xx)) * 4
                buf[pos : pos + 4] = bytes(rgba)

    for f in range(frames):
        bob = (0, -6, 0, 5)[f]
        arm_dy = (-10, 4, -6, 10)[f]
        if variant == "psx_phantom":
            robe = (134, 239, 172, 255) if f % 2 == 0 else (74, 222, 128, 255)
            skull = (244, 244, 245, 255)
            eye = (239, 68, 68, 255)
            # Floating low-poly/pixel phantom
            _fill_rect(f, 36, 48 + bob, 56, 62, (20, 83, 45, 255))
            _fill_rect(f, 40, 52 + bob, 48, 54, robe)
            _fill_rect(f, 34, 14 + bob, 60, 44, (24, 24, 27, 255))
            _fill_rect(f, 38, 18 + bob, 52, 36, skull)
            _fill_rect(f, 46, 30 + bob, 12, 12, eye)
            _fill_rect(f, 70, 30 + bob, 12, 12, eye)
            # Arms reaching out
            _fill_rect(f, 16, 56 + bob + arm_dy, 22, 14, skull)
            _fill_rect(f, 90, 56 + bob - arm_dy, 22, 14, skull)
        else:
            # Indie gamedev chibi character + coffee mug + typing hands
            hair = (20, 22, 42, 255)
            skin = (253, 224, 200, 255)
            hoodie = (59, 130, 246, 255)
            accent = (250, 204, 21, 255)
            # Legs / subtle squash
            _fill_rect(f, 44, 96, 16, 26, (30, 41, 59, 255))
            _fill_rect(f, 68, 96, 16, 26, (30, 41, 59, 255))
            # Hoodie torso
            _fill_rect(f, 34, 56 + bob, 60, 44, hoodie)
            _fill_rect(f, 52, 58 + bob, 24, 8, accent)
            # Head + anime bangs
            _fill_rect(f, 32, 14 + bob, 64, 46, skin)
            _fill_rect(f, 30, 10 + bob, 68, 18, hair)
            _fill_rect(f, 30, 18 + bob, 12, 24, hair)
            _fill_rect(f, 86, 18 + bob, 12, 24, hair)
            # Blink on frame 2
            eye_h = 3 if f == 2 else 10
            _fill_rect(f, 46, 36 + bob, 9, eye_h, (15, 23, 42, 255))
            _fill_rect(f, 73, 36 + bob, 9, eye_h, (15, 23, 42, 255))
            # Moving arms
            _fill_rect(f, 16, 62 + bob + arm_dy, 18, 14, hoodie)
            _fill_rect(f, 94, 62 + bob - arm_dy, 18, 14, hoodie)
            _fill_rect(f, 100, 50 + bob - arm_dy, 14, 16, (226, 232, 240, 255))  # Coffee mug

    return _write_rgba_png(out_path, width, fh, bytes(buf))


def normalize_gif_to_mp4(src_path: Path, out_dir: Path = NORMALIZED_CACHE_DIR, fps: int = 30) -> Path:
    """Convert animated GIFs into smooth, even-dimension H.264 yuv420p MP4 clips for Remotion."""
    if not src_path.exists():
        raise FileNotFoundError(f"Missing media file: {src_path}")
    if src_path.suffix.lower() != ".gif":
        return src_path
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return src_path
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{src_path.stem}_{src_path.stat().st_size}.mp4"
    if out_mp4.exists() and out_mp4.stat().st_size > 2048:
        return out_mp4

    proc = subprocess.run(
        [
            ffmpeg, "-y", "-i", str(src_path),
            "-movflags", "+faststart",
            "-pix_fmt", "yuv420p",
            "-vf", f"fps={fps},scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=lanczos",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an",
            str(out_mp4),
        ],
        capture_output=True, text=True, timeout=60, check=False,
    )
    if proc.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 2048:
        return out_mp4
    return src_path


def search_openverse_images(query: str, limit: int = 5, timeout: int = 12) -> list[dict[str, Any]]:
    """Query Openverse REST API (no API key required) filtered strictly to commercially licensed media."""
    enc = urllib.parse.quote_plus(query.strip())
    url = f"https://api.openverse.org/v1/images/?q={enc}&license_type=commercial&page_size={max(1, min(10, limit))}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KasugaCreativeStudio/1.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))
        out: list[dict[str, Any]] = []
        for item in data.get("results") or []:
            img_url = str(item.get("url") or "").strip()
            lic = str(item.get("license") or "").lower()
            if not img_url or not any(ok in lic for ok in ("cc0", "pdm", "by")):
                continue
            out.append({
                "id": f"openverse_{item.get('id')}",
                "title": str(item.get("title") or query)[:80],
                "url": img_url,
                "source": "openverse_api_no_key",
                "license": str(item.get("license_version") and f"{lic}-{item.get('license_version')}" or lic),
                "commercial_permission": True,
                "attribution_required": "cc0" not in lic and "pdm" not in lic,
                "creator": str(item.get("creator") or ""),
                "format": Path(urllib.parse.urlparse(img_url).path).suffix.lower() or ".jpg",
                "tags": [t.get("name", "") for t in (item.get("tags") or [])[:6] if isinstance(t, dict)],
                "verification_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            })
        return out
    except Exception:
        return []


def search_wikimedia_images(query: str, limit: int = 5, timeout: int = 12) -> list[dict[str, Any]]:
    """Query Wikimedia Commons Action API (no API key required) verifying commercial licenses."""
    enc = urllib.parse.quote_plus(query.strip())
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=search"
        f"&gsrsearch={enc}&gsrnamespace=6&gsrlimit={max(1, min(10, limit))}"
        f"&prop=imageinfo&iiprop=url|extmetadata&format=json"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KasugaCreativeStudio/1.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))
        pages = ((data.get("query") or {}).get("pages") or {}).values()
        out: list[dict[str, Any]] = []
        for pg in pages:
            ii = (pg.get("imageinfo") or [{}])[0]
            img_url = str(ii.get("url") or "").strip()
            ext = Path(urllib.parse.urlparse(img_url).path).suffix.lower()
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                continue
            meta = ii.get("extmetadata") or {}
            lic = str((meta.get("LicenseShortName") or {}).get("value") or "").strip()
            lic_low = lic.lower()
            if not any(ok in lic_low for ok in ("cc0", "public domain", "cc by")):
                continue
            out.append({
                "id": f"wikimedia_{pg.get('pageid')}",
                "title": str(pg.get("title") or query)[:80],
                "url": img_url,
                "source": "wikimedia_commons_api_no_key",
                "license": lic,
                "commercial_permission": True,
                "attribution_required": "cc0" not in lic_low and "public domain" not in lic_low,
                "format": ext,
                "tags": [w.lower() for w in query.split()[:5]],
                "verification_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            })
        return out
    except Exception:
        return []


def download_verified_media(url: str, dest_path: Path, timeout: int = 20) -> Path | None:
    """Download image/video media and verify magic bytes before caching."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KasugaCreativeStudio/1.0"})
        raw = urllib.request.urlopen(req, timeout=timeout).read()
        is_valid = (
            raw.startswith(b"\xff\xd8\xff")
            or raw.startswith(b"\x89PNG")
            or raw.startswith(b"RIFF")
            or raw.startswith(b"GIF8")
            or (len(raw) > 8 and raw[4:8] == b"ftyp")
        )
        if not is_valid or len(raw) < 2048:
            return None
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.write_bytes(raw)
        return dest_path
    except Exception:
        return None


def _default_library_seed() -> dict[str, Any]:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return {
        "schema_version": 1,
        "updated_at": today,
        "policies": {
            "no_discontinued_apis": True,
            "no_unauthorized_scraping": True,
            "no_api_key_sources": ["openverse_api", "wikimedia_commons_api", "aihorde_anonymous"],
            "commercial_filter_required": True,
        },
        "assets": [
            {
                "id": "sprite_dev_chibi",
                "category": "characters_sprites",
                "path": "ad_studio/assets/sprites/dev_chibi_sheet.png",
                "source": "ad_studio_procedural_pixel_sprite",
                "license": "CC0-1.0",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "png_spritesheet_4x128",
                "tags": ["anime", "indie_dev", "character", "coffee", "coding", "comedy"],
                "mood": "relatable_chaos",
                "account_relevance": ["kasujin", "kasuga", "su3yaki"],
                "verification_date": today,
            },
            {
                "id": "sprite_psx_phantom",
                "category": "characters_sprites",
                "path": "ad_studio/assets/sprites/psx_phantom_sheet.png",
                "source": "ad_studio_procedural_pixel_sprite",
                "license": "CC0-1.0",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "png_spritesheet_4x128",
                "tags": ["psx", "horror", "phantom", "retro", "suspense"],
                "mood": "eerie_horror",
                "account_relevance": ["kasuga", "su3yaki"],
                "verification_date": today,
            },
            {
                "id": "rig_skeletal_indie_dev",
                "category": "characters_sprites",
                "path": "ad_studio/remotion/src/AnimatedCharacter2D.tsx",
                "source": "ad_studio_hierarchical_skeletal_rig",
                "license": "MIT",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "tsx_skeletal_fk",
                "tags": ["character", "skeletal", "frustration", "relief", "proud", "realization"],
                "mood": "expressive",
                "account_relevance": ["kasujin", "kasuga", "su3yaki"],
                "verification_date": today,
            },
            {
                "id": "3d_glitch_clones_diorama",
                "category": "three_d_assets",
                "path": "ad_studio/remotion/src/ThreeScene.tsx#glitch_clones",
                "source": "ad_studio_threejs_procedural",
                "license": "MIT",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "threejs_webgl_scene",
                "tags": ["clones", "bug", "glitch", "3d", "anime", "rigging"],
                "mood": "chaotic_comedic",
                "account_relevance": ["kasujin"],
                "verification_date": today,
            },
            {
                "id": "3d_psx_alley_diorama",
                "category": "three_d_assets",
                "path": "ad_studio/remotion/src/ThreeScene.tsx#psx_alley",
                "source": "ad_studio_threejs_procedural",
                "license": "MIT",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "threejs_webgl_scene",
                "tags": ["psx", "horror", "buildings", "alley", "retro", "1998"],
                "mood": "dark_suspense",
                "account_relevance": ["kasuga", "su3yaki"],
                "verification_date": today,
            },
            {
                "id": "3d_prop_turntable_diorama",
                "category": "three_d_assets",
                "path": "ad_studio/remotion/src/ThreeScene.tsx#prop_turntable",
                "source": "ad_studio_threejs_procedural",
                "license": "MIT",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "threejs_webgl_scene",
                "tags": ["props", "turntable", "3d", "showcase", "modular"],
                "mood": "clean_showcase",
                "account_relevance": ["kasuga", "kasujin", "su3yaki"],
                "verification_date": today,
            },
            {
                "id": "env_25d_parallax_depth",
                "category": "images_backgrounds",
                "path": "ad_studio/remotion/src/Parallax25DScene.tsx",
                "source": "ad_studio_25d_depth_compositor",
                "license": "MIT",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "remotion_25d_css3d",
                "tags": ["2.5d", "parallax", "depth", "fog", "atmosphere", "cinematic"],
                "mood": "cinematic",
                "account_relevance": ["kasuga", "kasujin", "su3yaki"],
                "verification_date": today,
            },
            {
                "id": "owned_drive_footage_bundles",
                "category": "stock_footage",
                "path": "RAW_CLIPS_FOLDER_ID (Google Drive) + itch.io Owned Previews",
                "source": "user_owned_product_assets",
                "license": "owned_commercial",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "mp4_gif_png",
                "tags": ["product", "proof", "blender", "unity", "psx", "anime", "buildings", "props"],
                "mood": "product_proof",
                "account_relevance": ["kasuga", "kasujin", "su3yaki"],
                "verification_date": today,
            },
            {
                "id": "curated_drive_reactions",
                "category": "gifs_reactions",
                "path": "RAW_CLIPS_FOLDER_ID/Reactions (normalized GIF->MP4)",
                "source": "user_curated_drive_reactions",
                "license": "curated_fair_use_or_permitted",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "mp4_from_gif",
                "tags": ["reaction", "meme", "shock", "frustration", "relief"],
                "mood": "comedic_reaction",
                "account_relevance": ["kasuga", "kasujin", "su3yaki"],
                "verification_date": today,
            },
            {
                "id": "vfx_chromatic_motion_pack",
                "category": "visual_effects",
                "path": "ad_studio/remotion/src/MotionVFXLayer.tsx",
                "source": "ad_studio_remotion_noise_shapes_vfx",
                "license": "MIT",
                "commercial_permission": True,
                "attribution_required": False,
                "format": "tsx_noise_shapes_shader",
                "tags": ["vfx", "speed_lines", "chromatic_glitch", "crt", "particles", "kinetic"],
                "mood": "high_energy",
                "account_relevance": ["kasuga", "kasujin", "su3yaki"],
                "verification_date": today,
            },
        ],
    }


def ensure_visual_asset_library(path: Path = LIBRARY_PATH) -> dict[str, Any]:
    """Ensure local sprite sheets exist and load/create searchable visual_asset_library.json."""
    generate_sprite_sheet_png(SPRITES_DIR / "dev_chibi_sheet.png", variant="dev_chibi")
    generate_sprite_sheet_png(SPRITES_DIR / "psx_phantom_sheet.png", variant="psx_phantom")
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("assets"):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    data = _default_library_seed()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data


def search_assets(
    query: str = "",
    category: str = "",
    commercial_only: bool = True,
    account_tag: str = "",
    path: Path = LIBRARY_PATH,
) -> list[dict[str, Any]]:
    """Search local visual asset library by keywords, category, account, and commercial license."""
    lib = ensure_visual_asset_library(path)
    q_tokens = {t for t in re.findall(r"[a-z0-9_.]+", query.lower()) if len(t) > 1}
    matches: list[tuple[int, dict[str, Any]]] = []
    for item in lib.get("assets") or []:
        if category and item.get("category") != category:
            continue
        if commercial_only and not item.get("commercial_permission"):
            continue
        if account_tag:
            rel = [str(a).lower() for a in (item.get("account_relevance") or [])]
            if rel and account_tag.lower() not in rel:
                continue
        hay = " ".join([
            str(item.get("id") or ""),
            str(item.get("mood") or ""),
            " ".join(str(t) for t in (item.get("tags") or [])),
        ]).lower()
        score = sum(2 for tok in q_tokens if tok in hay) if q_tokens else 1
        if score > 0 or not q_tokens:
            matches.append((score, item))
    matches.sort(key=lambda x: x[0], reverse=True)
    return [m[1] for m in matches]
