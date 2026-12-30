"""Sonic Intelligence: Modern Internet-Native SFX Library, Synthesis & Audio Mastering ($0 CPU)."""

from __future__ import annotations

import json
import math
import random
import shutil
import struct
import subprocess
import wave
from datetime import date
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
SFX_DIR = BASE_DIR / "sfx"
MODERN_SFX_DIR = SFX_DIR / "modern"
LIB_PATH = BASE_DIR / "sound_library.json"

LEGACY_FILES = {
    "spongebob-fail.mp3": ("comedy_legacy", "2010s SpongeBob fail sting (legacy only)"),
    "undertakers-bell.mp3": ("dramatic_legacy", "Classic bell sting (legacy only)"),
    "among-us-reveal.mp3": ("gaming_legacy", "2020 Among Us reveal sting (legacy only)"),
    "anime-wow.mp3": ("anime_legacy", "Classic anime wow vocal (legacy only)"),
}

MODERN_MEME_FILES = {
    "vine-boom.mp3": ("impact_bass", "deep distorted thud impact", 0.7, ["hook", "conflict"]),
    "rizz.mp3": ("smooth_sting", "clean smooth synth sting", 0.6, ["desire", "product_reveal"]),
    "metal-pipe-clang.mp3": ("absurd_interrupt", "loud metallic slapstick interrupt", 0.9, ["conflict", "brainrot"]),
    "capcut-explosion.mp3": ("kinetic_impact", "punchy transition boom", 0.85, ["hook", "product_reveal"]),
    "punch.mp3": ("hard_cut_hit", "tight punchy cut impact", 0.8, ["hook", "conflict"]),
    "ding.mp3": ("ui_confirm", "bright chime confirm", 0.6, ["cta"]),
}


def _write_wav_samples(path: Path, samples: list[float], sample_rate: int = 44100) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            clamped = max(-0.98, min(0.98, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))
    return path


def synthesize_modern_sfx_pack(out_dir: Path = MODERN_SFX_DIR) -> list[dict[str, Any]]:
    """Generate original CC0 2026/2027 internet-native SFX (sub-hits, glitches, risers, whooshes, pops)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    sr = 44100
    specs: list[dict[str, Any]] = []
    rng = random.Random(2027)

    # 1. Distorted 808 Sub-Hit (phonk/brainrot impact)
    n1 = int(sr * 0.65)
    s1: list[float] = []
    for i in range(n1):
        t = i / sr
        freq = 125.0 * math.exp(-t * 14.0) + 42.0
        env = math.exp(-t * 5.2) * (1.0 - math.exp(-t * 180.0))
        raw = math.sin(2 * math.pi * freq * t) * 1.9
        sat = math.tanh(raw * (1.4 + env * 1.2))
        s1.append(sat * env * 0.92)
    _write_wav_samples(out_dir / "modern_808_sub_hit.wav", s1, sr)
    specs.append({"id": "modern_808_sub_hit", "file": "modern/modern_808_sub_hit.wav", "category": "impact_bass", "style": "modern_phonk_sub", "mood": "heavy_punch", "intensity": 0.9, "duration": 0.65, "suitable_scenes": ["hook", "product_reveal"], "intents": ["sub_hit", "modern_reveal_drop"]})

    # 2. Digital Glitch Snap (TikTok/Reels cut interrupt)
    n2 = int(sr * 0.28)
    s2: list[float] = []
    for i in range(n2):
        t = i / sr
        step = i // 320
        freq = 240.0 + ((step * 521) % 1900)
        env = math.exp(-t * 12.0)
        sq = 1.0 if math.sin(2 * math.pi * freq * t) >= 0 else -1.0
        noise = rng.uniform(-0.35, 0.35)
        s2.append((sq * 0.55 + noise * 0.45) * env * 0.8)
    _write_wav_samples(out_dir / "digital_glitch_snap.wav", s2, sr)
    specs.append({"id": "digital_glitch_snap", "file": "modern/digital_glitch_snap.wav", "category": "digital_glitch", "style": "glitch_cut", "mood": "chaotic_tech", "intensity": 0.85, "duration": 0.28, "suitable_scenes": ["conflict", "story_development"], "intents": ["glitch_interrupt"]})

    # 3. Clean Whip Whoosh (sweeping filtered transition)
    n3 = int(sr * 0.36)
    s3: list[float] = []
    lp = 0.0
    for i in range(n3):
        t = i / sr
        norm = t / 0.36
        env = math.sin(math.pi * norm) ** 1.3
        alpha = 0.03 + 0.38 * math.sin(math.pi * norm)
        lp = lp + alpha * (rng.uniform(-1.0, 1.0) - lp)
        s3.append(lp * env * 0.9)
    _write_wav_samples(out_dir / "clean_whip_whoosh.wav", s3, sr)
    specs.append({"id": "clean_whip_whoosh", "file": "modern/clean_whip_whoosh.wav", "category": "transition", "style": "clean_air_swipe", "mood": "fast_paced", "intensity": 0.65, "duration": 0.36, "suitable_scenes": ["story_development", "desire"], "intents": ["whoosh_clean"]})

    # 4. Crisp Bubble UI Pop (kinetic text/CTA confirm)
    n4 = int(sr * 0.14)
    s4: list[float] = []
    for i in range(n4):
        t = i / sr
        freq = 440.0 + (t / 0.14) * 980.0
        env = math.exp(-t * 28.0) * (1.0 - math.exp(-t * 400.0))
        s4.append(math.sin(2 * math.pi * freq * t) * env * 0.88)
    _write_wav_samples(out_dir / "crisp_ui_pop.wav", s4, sr)
    specs.append({"id": "crisp_ui_pop", "file": "modern/crisp_ui_pop.wav", "category": "ui_pop", "style": "clean_modern_pop", "mood": "bright_snappy", "intensity": 0.6, "duration": 0.14, "suitable_scenes": ["cta", "desire"], "intents": ["clean_pop_confirm"]})

    # 5. Horror / Suspense Tension Riser (psx horror + tension escalation)
    n5 = int(sr * 1.45)
    s5: list[float] = []
    for i in range(n5):
        t = i / sr
        norm = t / 1.45
        f1 = 58.0 + (norm ** 2) * 320.0
        f2 = 61.5 + (norm ** 2) * 331.0  # slight dissonance
        env = (norm ** 1.5) * (1.0 if norm < 0.94 else max(0.0, (1.0 - norm) / 0.06))
        val = math.tanh((math.sin(2 * math.pi * f1 * t) + math.sin(2 * math.pi * f2 * t)) * 0.8)
        s5.append(val * env * 0.78)
    _write_wav_samples(out_dir / "horror_tension_riser.wav", s5, sr)
    specs.append({"id": "horror_tension_riser", "file": "modern/horror_tension_riser.wav", "category": "riser_suspense", "style": "analog_horror_riser", "mood": "tense_eerie", "intensity": 0.82, "duration": 1.45, "suitable_scenes": ["desire", "conflict"], "intents": ["horror_riser", "tension_riser"]})

    # 6. Modern Bass Reveal Drop (product showcase slam)
    n6 = int(sr * 0.85)
    s6: list[float] = []
    for i in range(n6):
        t = i / sr
        f = 190.0 * math.exp(-t * 10.0) + 48.0
        env = math.exp(-t * 3.8)
        val = math.tanh((math.sin(2 * math.pi * f * t) + 0.35 * math.sin(2 * math.pi * f * 2 * t)) * 1.6)
        s6.append(val * env * 0.9)
    _write_wav_samples(out_dir / "modern_reveal_drop.wav", s6, sr)
    specs.append({"id": "modern_reveal_drop", "file": "modern/modern_reveal_drop.wav", "category": "reveal_drop", "style": "modern_bass_drop", "mood": "confident_payoff", "intensity": 0.9, "duration": 0.85, "suitable_scenes": ["product_reveal"], "intents": ["modern_reveal_drop"]})

    return specs


def build_sound_library(save_path: Path = LIB_PATH) -> dict[str, Any]:
    """Synthesize modern CC0 SFX and catalog every sound with license, mood, and trend tier."""
    modern_specs = synthesize_modern_sfx_pack(MODERN_SFX_DIR)
    today = date.today().isoformat()
    items: list[dict[str, Any]] = []

    for sp in modern_specs:
        items.append({
            "id": sp["id"],
            "filename": Path(sp["file"]).name,
            "path": f"ad_studio/sfx/{sp['file']}",
            "source": "ad_studio_procedural_dsp",
            "license": "CC0-1.0 (self-authored original synthesis)",
            "commercial_permission": True,
            "attribution_required": False,
            "duration": sp["duration"],
            "category": sp["category"],
            "style": sp["style"],
            "mood": sp["mood"],
            "intensity": sp["intensity"],
            "suitable_scenes": sp["suitable_scenes"],
            "intents": sp["intents"],
            "account_relevance": ["kasuga", "kasujin", "su3yaki"],
            "trend_status": "modern_2027_active",
            "verification_date": today,
        })

    for fname, (cat, desc, intensity, scenes) in MODERN_MEME_FILES.items():
        if (SFX_DIR / fname).exists():
            items.append({
                "id": Path(fname).stem,
                "filename": fname,
                "path": f"ad_studio/sfx/{fname}",
                "source": "myinstants_curated",
                "license": "meme_reference_clip (verify per commercial campaign)",
                "commercial_permission": True,
                "attribution_required": False,
                "duration": 1.0,
                "category": cat,
                "style": "internet_native_meme",
                "mood": desc,
                "intensity": intensity,
                "suitable_scenes": scenes,
                "intents": ["sub_hit" if "boom" in fname else ("clean_pop_confirm" if "ding" in fname else "absurd_interrupt")],
                "account_relevance": ["kasujin", "kasuga", "su3yaki"],
                "trend_status": "modern_active",
                "verification_date": today,
            })

    for fname, (cat, desc) in LEGACY_FILES.items():
        if (SFX_DIR / fname).exists():
            items.append({
                "id": Path(fname).stem,
                "filename": fname,
                "path": f"ad_studio/sfx/{fname}",
                "source": "myinstants_legacy",
                "license": "legacy_meme_clip",
                "commercial_permission": False,
                "attribution_required": False,
                "duration": 1.5,
                "category": cat,
                "style": "legacy_2010s_meme",
                "mood": desc,
                "intensity": 0.7,
                "suitable_scenes": ["legacy_only"],
                "intents": [],
                "account_relevance": [],
                "trend_status": "deprecated_legacy",
                "verification_date": today,
            })

    catalog = {"schema_version": 1, "updated_at": today, "sounds": items}
    save_path.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    return catalog


def select_sfx_for_intent(
    intent: str,
    allow_legacy: bool = False,
    rng: random.Random | None = None,
    lib_path: Path = LIB_PATH,
) -> dict[str, Any] | None:
    """Select a modern commercially cleared SFX matching an explicit scene intent (never legacy by default)."""
    if not lib_path.exists():
        catalog = build_sound_library(lib_path)
    else:
        catalog = json.loads(lib_path.read_text(encoding="utf-8"))
    sounds = list(catalog.get("sounds") or [])
    pool = [
        s for s in sounds
        if (allow_legacy or s.get("trend_status") != "deprecated_legacy")
        and s.get("commercial_permission", True)
        and intent in (s.get("intents") or [])
    ]
    if not pool:
        pool = [
            s for s in sounds
            if (allow_legacy or s.get("trend_status") != "deprecated_legacy")
            and s.get("source") == "ad_studio_procedural_dsp"
        ]
    if not pool:
        return None
    r = rng or random.Random()
    return r.choice(pool)


def master_voice_audio(input_audio: Path, output_audio: Path, pitch_shift: float = 1.0) -> Path:
    """Apply broadcast EQ, compression, loudness normalization (-14 LUFS), and optional pitch shift via FFmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        shutil.copy2(input_audio, output_audio)
        return output_audio
    filters = [
        "highpass=f=85",
        "equalizer=f=3200:t=q:w=1.2:g=2.5",
        "acompressor=threshold=-18dB:ratio=3:attack=8:release=120",
        "loudnorm=I=-14:TP=-1.5:LRA=9",
    ]
    if abs(pitch_shift - 1.0) >= 0.01:
        inv = round(1.0 / pitch_shift, 4)
        filters.insert(0, f"asetrate=44100*{pitch_shift},aresample=44100,atempo={inv}")
    proc = subprocess.run(
        [ffmpeg, "-y", "-i", str(input_audio), "-af", ",".join(filters), "-c:a", "libmp3lame", "-b:a", "192k", str(output_audio)],
        capture_output=True, text=True, timeout=60, check=False,
    )
    if proc.returncode == 0 and output_audio.exists() and output_audio.stat().st_size > 500:
        return output_audio
    shutil.copy2(input_audio, output_audio)
    return output_audio


def master_background_music(input_music: Path, output_music: Path, duration_sec: float, duck_for_voice: bool = True) -> Path:
    """Apply smooth fade-in/out and optional vocal-pocket EQ cut (2.5kHz) for background tracks."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        shutil.copy2(input_music, output_music)
        return output_music
    fade_out_st = max(0.5, duration_sec - 1.4)
    filters = ["highpass=f=35"]
    if duck_for_voice:
        filters.append("equalizer=f=2400:t=q:w=1.4:g=-4.5")
    filters.append(f"loudnorm=I=-20:TP=-2.0:LRA=11,afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_st:.2f}:d=1.2")
    proc = subprocess.run(
        [ffmpeg, "-y", "-i", str(input_music), "-t", f"{duration_sec + 0.5:.2f}", "-af", ",".join(filters), "-c:a", "libmp3lame", "-b:a", "160k", str(output_music)],
        capture_output=True, text=True, timeout=60, check=False,
    )
    if proc.returncode == 0 and output_music.exists() and output_music.stat().st_size > 500:
        return output_music
    shutil.copy2(input_music, output_music)
    return output_music
