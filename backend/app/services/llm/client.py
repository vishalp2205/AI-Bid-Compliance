"""
The one place that calls a hosted LLM, and the one place that implements the
record/replay/template fixture policy every AI-generated text in this
codebase follows (recommendation narratives in Phase 3, clarification
drafts in Phase 4).

LLM_RECORD_MODE (see the Phase 1 handoff -- "hosted API default with
recorded fixtures for a deterministic offline demo"):
  - "replay": never touches the network. Looks for a fixture previously
    recorded under (fixture_namespace, fixture_key); if found, returns it
    as generation_mode "llm_replay". If not found, returns (None,
    "template") -- the caller supplies its own deterministic fallback text.
  - "record": calls the live API if ANTHROPIC_API_KEY is set, and on
    success writes the response as a fixture for future replay
    ("llm_recorded"). No key, or any call failure, -> (None, "template").
  - anything else ("live"): calls the API every time ("llm_live"), never
    persists a fixture. Same fallback on failure.

A missing `anthropic` package, a missing key, or a network error at any
point returns None from call_llm() rather than raising -- nothing in this
codebase should ever fail a request because the AI extras aren't installed
or configured. This mirrors the OCR and portal-adapter graceful-degradation
already established in Phase 1/2.

LLM_PROVIDER selects which backend call_llm() actually talks to:
  - "anthropic" (default): the hosted Claude API, gated on ANTHROPIC_API_KEY.
  - "ollama": a locally-running Ollama server (OLLAMA_BASE_URL, default
    http://localhost:11434) serving OLLAMA_MODEL. Free, fully offline, no
    key -- the trade-off is response time and quality depend on the machine
    it runs on, which is exactly why this project defaults to the hosted
    provider. Same graceful-degradation contract: connection refused (Ollama
    not running), a model that hasn't been pulled, or a timeout all return
    None here rather than raising, and the caller falls back to its
    template exactly as it would for a missing Anthropic key.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger(__name__)


def _call_anthropic(prompt: str, max_tokens: int) -> str | None:
    if not settings.ANTHROPIC_API_KEY:
        return None
    try:
        import anthropic  # noqa: PLC0415 -- optional dependency, imported only when a key is configured

        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=20.0)
        response = client.messages.create(
            model=settings.LLM_MODEL,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in response.content if block.type == "text").strip() or None
    except Exception as exc:  # noqa: BLE001 -- any LLM problem degrades to the caller's template
        log.warning("llm_call_failed", extra={"reason": type(exc).__name__, "detail": str(exc)[:200], "provider": "anthropic"})
        return None


def _call_ollama(prompt: str, max_tokens: int) -> str | None:
    """Calls a locally-running Ollama server's /api/generate endpoint.

    A local model can take a while on the first call (the model has to load
    into memory) and is generally slower than a hosted API, so this uses a
    longer timeout than the Anthropic path. Anything going wrong here --
    Ollama not running, the model not pulled, a slow/timed-out machine --
    returns None, same contract as the Anthropic path, so the caller falls
    back to its template rather than the request failing outright.
    """
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate"
    payload = {
        "model": settings.OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"num_predict": max_tokens},
    }
    try:
        response = httpx.post(url, json=payload, timeout=120.0)
        response.raise_for_status()
        text = (response.json().get("response") or "").strip()
        return text or None
    except Exception as exc:  # noqa: BLE001 -- any LLM problem degrades to the caller's template
        log.warning("llm_call_failed", extra={"reason": type(exc).__name__, "detail": str(exc)[:200], "provider": "ollama"})
        return None


def call_llm(prompt: str, max_tokens: int = 400) -> str | None:
    provider = settings.LLM_PROVIDER
    if provider == "ollama":
        return _call_ollama(prompt, max_tokens)
    if provider == "anthropic":
        return _call_anthropic(prompt, max_tokens)
    # Unknown/unconfigured provider -- degrade to the caller's template
    # rather than guessing which backend was meant.
    log.warning("llm_provider_not_configured", extra={"provider": provider})
    return None


def _fixture_path(fixture_namespace: str, fixture_key: str) -> Path:
    return settings.fixture_path / fixture_namespace / f"{fixture_key}.json"


def generate_grounded_text(
    *, fixture_namespace: str, fixture_key: str, prompt: str, max_tokens: int = 400
) -> tuple[str | None, str]:
    """Returns (text, generation_mode). `text` is None exactly when the
    caller should fall back to its own deterministic template -- this
    function never raises and never blocks in replay mode."""
    mode = settings.LLM_RECORD_MODE

    if mode == "replay":
        path = _fixture_path(fixture_namespace, fixture_key)
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))["text"], "llm_replay"
            except (OSError, ValueError, KeyError):
                pass
        return None, "template"

    if mode == "record":
        text = call_llm(prompt, max_tokens=max_tokens)
        if text is None:
            return None, "template"
        path = _fixture_path(fixture_namespace, fixture_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"text": text, "model": settings.LLM_MODEL}), encoding="utf-8")
        return text, "llm_recorded"

    # any other mode ("live"): call, never persist
    text = call_llm(prompt, max_tokens=max_tokens)
    return (text, "llm_live") if text is not None else (None, "template")
