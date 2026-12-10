import json
import logging
import threading
from typing import Any

from ..config import Settings, get_settings

logger = logging.getLogger(__name__)

class GeminiError(RuntimeError):
    pass


# One request at a time to respect free-tier quotas.
_generation_lock = threading.Lock()


def _parse_json_from_text(text: str) -> str:
    """Return JSON string from model text; may be raw JSON or fenced."""
    raw = (text or "").strip()
    if not raw:
        raise GeminiError("Gemini returned an empty response.")
    # Strip common markdown fences if present.
    if raw.startswith("```"):
        # remove first fence line
        lines = raw.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        raw = "\n".join(lines).strip()
    # Try direct JSON parse validation by attempting loads in caller; here just return cleaned text.
    return raw


def generate_json_gemini(prompt: str, settings: Settings | None = None) -> str:
    """Generate JSON text using Google GenAI (Gemini). Returns response text (JSON string)."""
    cfg = settings or get_settings()
    if not cfg.gemini_api_key:
        raise GeminiError("GEMINI_API_KEY is not configured in backend/.env (or environment).")

    try:
        from google import genai
        from google.genai import types
    except Exception as exc:
        raise GeminiError(
            "Gemini SDK is not installed. Install dependency 'google-genai' in backend."
        ) from exc

    def _do_generate(model_name: str) -> str:
        client = genai.Client(api_key=cfg.gemini_api_key, http_options=types.HttpOptions(timeout=cfg.gemini_timeout_seconds * 1000))

        def _generate(max_output_tokens: int):
            # Use response_mime_type for JSON when supported
            try:
                return client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=cfg.gemini_temperature,
                        max_output_tokens=max_output_tokens,
                        response_mime_type="application/json",
                    ),
                )
            except TypeError:
                # Older signature without response_mime_type kw in some versions
                return client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=cfg.gemini_temperature,
                        max_output_tokens=max_output_tokens,
                    ),
                )

        def _finish_reason(resp) -> str:
            try:
                candidate = resp.candidates[0]
            except Exception:
                return ''
            reason = getattr(candidate, 'finish_reason', None)
            name = getattr(reason, 'name', None) or str(reason or '')
            return str(name).upper()

        def _response_text(resp) -> str:
            text = (getattr(resp, "text", None) or "").strip()
            if text:
                return text
            # Try candidates
            try:
                cand = resp.candidates[0]
                parts = cand.content.parts
                return "".join(getattr(p, "text", "") or "" for p in parts).strip()
            except Exception:
                return ""

        # Gemini 3 thinking models count reasoning tokens against max_output_tokens,
        # so a small budget truncates the JSON answer. Retry with more headroom when
        # the response stops for MAX_TOKENS instead of failing on a partial answer.
        max_output_tokens = max(int(cfg.gemini_max_output_tokens or 0), 1024)
        for _ in range(3):
            resp = _generate(max_output_tokens)
            if _finish_reason(resp) == 'MAX_TOKENS':
                max_output_tokens = min(max(max_output_tokens * 2, 4096), 32768)
                continue
            text = _response_text(resp)
            if not text:
                raise GeminiError("Gemini returned an empty response.")
            return _parse_json_from_text(text)
        raise GeminiError(
            "Gemini response was truncated before the answer JSON was complete. "
            "Increase EXAMPREP_GEMINI_MAX_OUTPUT_TOKENS to leave room for reasoning tokens."
        )

    with _generation_lock:
        # Try configured model first, then a small fallback list for common names
        tried: list[str] = []
        last_exc: Exception | None = None
        candidates = [
            cfg.gemini_model,
            "gemini-3-flash-preview",
            "gemini-2.5-flash",
            "gemini-flash-latest",
        ]
        seen = set()
        for m in candidates:
            m = (m or "").strip()
            if not m or m in seen:
                continue
            seen.add(m)
            tried.append(m)
            try:
                return _do_generate(m)
            except Exception as exc:
                msg = str(exc).lower()
                # If model not found / not supported, try next candidate
                if "not found" in msg or "unsupported" in msg or "not supported" in msg or "does not exist" in msg or "no longer available" in msg:
                    logger.warning("Gemini model %s not available, trying fallback: %s", m, exc)
                    continue
                # For auth/quota/bad request, do not keep trying blindly
                raise GeminiError(f"Gemini API error: {exc}") from exc
        raise GeminiError(f"Gemini model not available. Tried: {', '.join(tried)}. Last error: {last_exc}")