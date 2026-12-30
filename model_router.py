"""Model-Agnostic AI Orchestration & Quota-Aware Router ($0 Free-Tier + Local Fallbacks)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
REGISTRY_PATH = BASE_DIR / "model_registry.json"
CACHE_DIR = BASE_DIR / "state" / "ai_cache"


class ModelRouterError(RuntimeError):
    """Structured error raised when no provider for a capability succeeds."""


class QuotaExhaustedError(ModelRouterError):
    """Raised when a provider reports RPD exhaustion (stops retries immediately)."""

    def __init__(self, provider: str, quota_type: str, message: str, retry_delay_sec: float | None = None):
        self.provider = provider
        self.quota_type = quota_type
        self.message = message
        self.retry_delay_sec = retry_delay_sec
        super().__init__(f"[{provider}] HTTP 429/{quota_type} (retry={retry_delay_sec}s): {message}")


def load_registry(path: Path = REGISTRY_PATH) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("models") or [])


def select_models_for_capability(
    capability: str,
    registry: list[dict[str, Any]] | None = None,
    require_available: bool = True,
) -> list[dict[str, Any]]:
    """Return ordered list of registered models supporting `capability`."""
    reg = registry if registry is not None else load_registry()
    matches = [
        m for m in reg
        if capability in (m.get("capability") or [])
        and (not require_available or not str(m.get("availability") or "").startswith("blocked_"))
    ]
    matches.sort(key=lambda m: int(m.get("priority") or 50))
    return matches


def _redact_secrets(text: str) -> str:
    text = re.sub(r"key=[A-Za-z0-9._-]+", "key=REDACTED", text or "")
    text = re.sub(r"Bearer\s+[A-Za-z0-9._-]+", "Bearer REDACTED", text)
    return text


def classify_http_error(provider: str, status: int, body_text: str) -> QuotaExhaustedError | ModelRouterError:
    clean = _redact_secrets(body_text)[:500]
    msg = clean
    details: list[Any] = []
    retry_delay: float | None = None
    try:
        parsed = json.loads(clean)
        err = parsed.get("error") or {}
        msg = str(err.get("message") or msg)
        details = list(err.get("details") or [])
    except json.JSONDecodeError:
        pass

    blob = f"{msg} {json.dumps(details)}".lower()
    if status == 429:
        if any(k in blob for k in ("perday", "per_day", "rpd", "daily", "free_tier_requests")):
            qtype = "RPD"
        elif any(k in blob for k in ("token", "tpm")):
            qtype = "TPM"
        else:
            qtype = "RPM"
    elif status == 503:
        qtype = "CAPACITY"
    elif status == 402:
        qtype = "BILLING_REQUIRED"
    else:
        return ModelRouterError(f"[{provider}] HTTP {status}: {msg}")

    for d in details:
        if isinstance(d, dict) and d.get("retryDelay"):
            m = re.search(r"(\d+(?:\.\d+)?)", str(d["retryDelay"]))
            if m:
                retry_delay = float(m.group(1))
    if retry_delay is None:
        m = re.search(r"retry in (\d+(?:\.\d+)?)s", msg, re.I)
        if m:
            retry_delay = float(m.group(1))
    return QuotaExhaustedError(provider, qtype, msg, retry_delay_sec=retry_delay)


class ModelRouter:
    """Routes text, JSON, vision, and image generation across free $0 providers with caching."""

    def __init__(
        self,
        cache_dir: Path = CACHE_DIR,
        groq_key: str | None = None,
        gemini_keys: str | None = None,
    ):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.groq_key = (groq_key if groq_key is not None else os.getenv("GROQ_API_KEY", "")).strip()
        raw_gem = (gemini_keys if gemini_keys is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        self.gemini_keys = [k.strip() for k in raw_gem.split(",") if k.strip()]
        self.registry = load_registry()
        self.exhausted_providers: set[str] = set()
        self.call_count = 0

    def _cache_path(self, namespace: str, key_material: str, ext: str = ".json") -> Path:
        digest = hashlib.sha256(key_material.encode("utf-8")).hexdigest()[:20]
        return self.cache_dir / f"{namespace}_{digest}{ext}"

    def generate_json(
        self,
        prompt: str,
        capability: str = "script",
        temperature: float = 0.85,
        max_tokens: int = 2400,
        use_cache: bool = True,
        cache_salt: str = "",
        image_paths: list[Path] | None = None,
    ) -> dict[str, Any]:
        """Generate structured JSON using highest-priority healthy provider for capability."""
        cfile = self._cache_path(capability, f"{prompt}|{cache_salt}")
        if use_cache and cfile.exists():
            try:
                cached = json.loads(cfile.read_text(encoding="utf-8"))
                if isinstance(cached, dict):
                    cached["_cached"] = True
                    return cached
            except (OSError, json.JSONDecodeError):
                pass

        candidates = select_models_for_capability(capability, self.registry)
        last_err: Exception | None = None

        for entry in candidates:
            provider = str(entry.get("provider") or "")
            model = str(entry.get("model_name") or "")
            if provider in self.exhausted_providers:
                continue

            if provider == "groq" and self.groq_key:
                try:
                    res = self._call_groq(model, prompt, temperature, max_tokens, image_paths=image_paths)
                    self.call_count += 1
                    res["_provider"] = f"groq/{model}"
                    if use_cache:
                        cfile.write_text(json.dumps(res, indent=2), encoding="utf-8")
                    return res
                except QuotaExhaustedError as qerr:
                    last_err = qerr
                    if qerr.quota_type in {"RPD", "BILLING_REQUIRED"}:
                        self.exhausted_providers.add("groq")
                    elif qerr.retry_delay_sec and qerr.retry_delay_sec <= 20:
                        time.sleep(qerr.retry_delay_sec + 1.0)
                except Exception as exc:
                    last_err = exc

            elif provider == "gemini" and self.gemini_keys:
                for gkey in self.gemini_keys:
                    try:
                        res = self._call_gemini(gkey, model, prompt, temperature, max_tokens, image_paths=image_paths)
                        self.call_count += 1
                        res["_provider"] = f"gemini/{model}"
                        if use_cache:
                            cfile.write_text(json.dumps(res, indent=2), encoding="utf-8")
                        return res
                    except QuotaExhaustedError as qerr:
                        last_err = qerr
                        if qerr.quota_type == "RPD":
                            continue  # try next project key if provided
                        break
                    except Exception as exc:
                        last_err = exc
                        continue

        if isinstance(last_err, QuotaExhaustedError):
            raise last_err
        raise ModelRouterError(f"No provider succeeded for capability='{capability}': {last_err}")

    def _call_groq(
        self,
        model: str,
        prompt: str,
        temperature: float,
        max_tokens: int,
        image_paths: list[Path] | None = None,
    ) -> dict[str, Any]:
        if image_paths:
            content: Any = [{"type": "text", "text": prompt}]
            for p in image_paths[:4]:
                if p.exists():
                    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
                    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
                    content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
        else:
            content = prompt

        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps({
                "model": model,
                "messages": [{"role": "user", "content": content}],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "response_format": {"type": "json_object"},
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.groq_key}",
                "User-Agent": "Mozilla/5.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            raise classify_http_error("groq", exc.code, body) from exc
        raw_txt = ((data.get("choices") or [{}])[0].get("message") or {}).get("content", "")
        parsed = json.loads(str(raw_txt))
        if not isinstance(parsed, dict):
            raise ModelRouterError("Groq response was not a JSON object.")
        return parsed

    def _call_gemini(
        self,
        api_key: str,
        model: str,
        prompt: str,
        temperature: float,
        max_tokens: int,
        image_paths: list[Path] | None = None,
    ) -> dict[str, Any]:
        parts: list[dict[str, Any]] = [{"text": prompt}]
        for p in (image_paths or [])[:4]:
            if p.exists():
                mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
                parts.append({
                    "inlineData": {
                        "mimeType": mime,
                        "data": base64.b64encode(p.read_bytes()).decode("ascii"),
                    }
                })
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=json.dumps({
                "contents": [{"parts": parts}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                    "responseMimeType": "application/json",
                },
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            raise classify_http_error("gemini", exc.code, body) from exc
        raw_txt = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
        parsed = json.loads(str(raw_txt))
        if not isinstance(parsed, dict):
            raise ModelRouterError("Gemini response was not a JSON object.")
        return parsed

    def generate_image(
        self,
        prompt: str,
        out_path: Path,
        width: int = 720,
        height: int = 1280,
        seed: int = 42,
        allow_network: bool = True,
        style_reference: str = "",
    ) -> tuple[Path, str]:
        """Generate/fetch scene visual via $0 cascade (Cloudflare AI -> Pollinations -> AI Horde -> Openverse -> procedural SVG)."""
        out_path.parent.mkdir(parents=True, exist_ok=True)
        styled_prompt = f"{prompt}, {style_reference}".strip(", ") if style_reference else prompt

        def _is_valid_img(raw: bytes) -> str:
            if raw.startswith(b"\xff\xd8\xff"):
                return ".jpg"
            if raw.startswith(b"\x89PNG"):
                return ".png"
            if raw.startswith(b"RIFF") and b"WEBP" in raw[:16]:
                return ".webp"
            return ""

        if allow_network:
            # 1) Cloudflare Workers AI free tier (10k Neurons/day, FLUX.1-schnell)
            cf_acct = os.getenv("CF_ACCOUNT_ID", "").strip()
            cf_tok = os.getenv("CF_API_TOKEN", "").strip()
            if cf_acct and cf_tok:
                try:
                    cf_url = f"https://api.cloudflare.com/client/v4/accounts/{cf_acct}/ai/run/@cf/black-forest-labs/flux-1-schnell"
                    req = urllib.request.Request(
                        cf_url,
                        data=json.dumps({"prompt": styled_prompt[:450], "num_steps": 4}).encode("utf-8"),
                        headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json"},
                        method="POST",
                    )
                    raw = urllib.request.urlopen(req, timeout=25).read()
                    ext = _is_valid_img(raw)
                    if ext and len(raw) > 4096:
                        dest = out_path.with_suffix(ext)
                        dest.write_bytes(raw)
                        return dest, "cloudflare/@cf/flux-1-schnell"
                    try:
                        j = json.loads(raw.decode("utf-8"))
                        b64 = ((j.get("result") or {}).get("image")) or ""
                        if b64:
                            img_bytes = base64.b64decode(b64)
                            ext = _is_valid_img(img_bytes)
                            if ext and len(img_bytes) > 4096:
                                dest = out_path.with_suffix(ext)
                                dest.write_bytes(img_bytes)
                                return dest, "cloudflare/@cf/flux-1-schnell"
                    except Exception:
                        pass
                except Exception:
                    pass

            # 2) Pollinations (gen.pollinations.ai if keyed, else image.pollinations.ai)
            plln_key = os.getenv("POLLINATIONS_API_KEY", "").strip()
            enc = urllib.parse.quote(styled_prompt[:380])
            urls = (
                [f"https://gen.pollinations.ai/image/{enc}?width={width}&height={height}&seed={seed}&model=flux&nologo=true"]
                if plln_key else
                [f"https://image.pollinations.ai/prompt/{enc}?width={width}&height={height}&seed={seed}&model=flux&nologo=true"]
            )
            for u in urls:
                try:
                    hdrs = {"User-Agent": "Mozilla/5.0"}
                    if plln_key:
                        hdrs["Authorization"] = f"Bearer {plln_key}"
                    raw = urllib.request.urlopen(urllib.request.Request(u, headers=hdrs), timeout=18).read()
                    ext = _is_valid_img(raw)
                    if ext and len(raw) > 4096:
                        dest = out_path.with_suffix(ext)
                        dest.write_bytes(raw)
                        return dest, "pollinations/flux"
                except Exception:
                    pass

            # 3) AI Horde / Stable Horde (100% free open-source distributed grid; anonymous key 0000000000)
            horde_key = os.getenv("AI_HORDE_API_KEY", "0000000000").strip() or "0000000000"
            try:
                h_headers = {
                    "apikey": horde_key,
                    "Content-Type": "application/json",
                    "Client-Agent": "KasugaCreativeStudio:1.0:cloud",
                }
                hw = 512
                hh = 896 if height > width else 512
                payload = {
                    "prompt": styled_prompt[:400],
                    "params": {"width": hw, "height": hh, "steps": 18, "n": 1, "seed": str(seed)},
                    "nsfw": False,
                    "censor_nsfw": True,
                }
                req = urllib.request.Request(
                    "https://aihorde.net/api/v2/generate/async",
                    data=json.dumps(payload).encode("utf-8"),
                    headers=h_headers,
                    method="POST",
                )
                job = json.loads(urllib.request.urlopen(req, timeout=12).read().decode("utf-8"))
                job_id = str(job.get("id") or "")
                if job_id:
                    deadline = time.time() + 28.0
                    while time.time() < deadline:
                        time.sleep(3.0)
                        chk = json.loads(urllib.request.urlopen(
                            urllib.request.Request(f"https://aihorde.net/api/v2/generate/check/{job_id}", headers=h_headers),
                            timeout=10,
                        ).read().decode("utf-8"))
                        if chk.get("done"):
                            stat = json.loads(urllib.request.urlopen(
                                urllib.request.Request(f"https://aihorde.net/api/v2/generate/status/{job_id}", headers=h_headers),
                                timeout=12,
                            ).read().decode("utf-8"))
                            gens = stat.get("generations") or []
                            if gens and not gens[0].get("censored") and gens[0].get("img"):
                                img_url = str(gens[0]["img"])
                                if img_url.startswith("http"):
                                    raw = urllib.request.urlopen(urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read()
                                else:
                                    raw = base64.b64decode(img_url)
                                ext = _is_valid_img(raw)
                                if ext and len(raw) > 4096:
                                    dest = out_path.with_suffix(ext)
                                    dest.write_bytes(raw)
                                    return dest, f"aihorde/{gens[0].get('model', 'sd')}"
                            break
            except Exception:
                pass

        # Deterministic $0 stylized viewport/story illustration SVG fallback (zero debug text on screen)
        svg_path = out_path.with_suffix(".svg")
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            '<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#090a14"/><stop offset="100%" stop-color="#17132b"/>'
            '</linearGradient></defs>'
            f'<rect width="{width}" height="{height}" fill="url(#bg)"/>'
            '<g opacity="0.24" stroke="#6366f1" stroke-width="2">'
            '<line x1="0" y1="760" x2="720" y2="760"/><line x1="0" y1="900" x2="720" y2="900"/>'
            '<line x1="180" y1="620" x2="60" y2="1280"/><line x1="540" y1="620" x2="660" y2="1280"/>'
            '</g>'
            '<rect x="64" y="250" width="592" height="410" rx="18" fill="#0d111c" stroke="#f59e0b" stroke-width="4"/>'
            '<rect x="64" y="250" width="592" height="44" rx="12" fill="#181e30"/>'
            '<circle cx="96" cy="272" r="8" fill="#ef4444"/><circle cx="122" cy="272" r="8" fill="#f59e0b"/><circle cx="148" cy="272" r="8" fill="#22c55e"/>'
            '<g fill="#64748b" opacity="0.9">'
            '<circle cx="168" cy="365" r="22"/><rect x="140" y="395" width="56" height="125" rx="16"/>'
            '<circle cx="263" cy="355" r="22"/><rect x="235" y="385" width="56" height="135" rx="16"/>'
            '<circle cx="358" cy="360" r="22"/><rect x="330" y="390" width="56" height="130" rx="16"/>'
            '<circle cx="453" cy="355" r="22"/><rect x="425" y="385" width="56" height="135" rx="16"/>'
            '<circle cx="548" cy="365" r="22"/><rect x="520" y="395" width="56" height="125" rx="16"/>'
            '</g>'
            '</svg>'
        )
        svg_path.write_text(svg, encoding="utf-8")
        return svg_path, "local/procedural_svg"
