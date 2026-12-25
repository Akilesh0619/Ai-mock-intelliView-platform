import json
import os
from pathlib import Path
import re
import time
from typing import Any
from dotenv import load_dotenv
import httpx
from flask import current_app, has_app_context

PLACEHOLDER_KEYS = {"", "your_google_gemini_api_key", "your_api_key_here"}
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_FALLBACK_MODELS = (
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-flash-lite-latest",
    "gemini-3.5-flash-lite",
)
RETRYABLE_ERROR_CODES = {
    "service_unavailable",
    "rate_limited",
    "timeout",
    "network_error",
    "empty_response",
    "invalid_response",
    "invalid_json",
}
NON_RETRYABLE_CODES = {"missing_api_key", "auth_error", "api_error"}


class GeminiError(Exception):
    """Structured error raised when Gemini API fails or returns invalid data."""

    def __init__(self, code: str, message: str, status_code: int = 503):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _build_model_candidates(primary_model: str, fallback_raw: str | None = None) -> list[str]:
    """Build an ordered, deduplicated list of primary + fallback Gemini models."""
    fallbacks = (
        [m.strip() for m in fallback_raw.split(",") if m.strip()]
        if fallback_raw is not None and fallback_raw.strip()
        else list(DEFAULT_FALLBACK_MODELS)
    )
    ordered = [primary_model.strip() or DEFAULT_GEMINI_MODEL, *fallbacks]
    seen: set[str] = set()
    candidates: list[str] = []
    for name in ordered:
        if name and name not in seen:
            seen.add(name)
            candidates.append(name)
    return candidates


def _get_gemini_config() -> tuple[str, str, int]:
    api_key, models, timeout = _get_gemini_settings()
    return api_key, models[0], timeout


def _get_gemini_settings() -> tuple[str, list[str], int]:
    if has_app_context():
        api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
        model = (current_app.config.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
        fallback_raw = current_app.config.get("GEMINI_FALLBACK_MODELS")
        timeout = int(current_app.config.get("GEMINI_TIMEOUT_SECONDS", 45))
        if api_key in PLACEHOLDER_KEYS and not current_app.config.get("TESTING"):
            load_dotenv(ENV_PATH, override=True)
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            model = os.getenv("GEMINI_MODEL", model).strip()
            fallback_raw = os.getenv("GEMINI_FALLBACK_MODELS", fallback_raw or "")
    else:
        load_dotenv(ENV_PATH)
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
        fallback_raw = os.getenv("GEMINI_FALLBACK_MODELS")
        timeout = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "45"))
    return api_key, _build_model_candidates(model, fallback_raw), timeout


def is_gemini_configured() -> bool:
    api_key, _, _ = _get_gemini_settings()
    return api_key not in PLACEHOLDER_KEYS


def _extract_json_payload(raw_text: str) -> Any:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", text, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError as exc:
                raise GeminiError("invalid_json", "Gemini returned malformed JSON.", 502) from exc
        raise GeminiError("invalid_json", "Gemini did not return valid JSON.", 502)


def _extract_error_detail(response: httpx.Response) -> str:
    try:
        err_body = response.json()
        return str(err_body.get("error", {}).get("message", "")).strip()
    except ValueError:
        return response.text[:200].strip()


def _invoke_model_json(
    client: httpx.Client,
    model: str,
    api_key: str,
    payload: dict[str, Any],
    timeout: float,
) -> Any:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        response = client.post(url, params={"key": api_key}, json=payload, timeout=timeout)
    except httpx.TimeoutException as exc:
        raise GeminiError("timeout", "Gemini API timed out. Please retry.", 504) from exc
    except httpx.RequestError as exc:
        raise GeminiError("network_error", f"Could not reach Gemini API: {exc}", 503) from exc

    if response.status_code == 429:
        raise GeminiError("rate_limited", "Gemini API rate limit reached. Please retry shortly.", 429)
    if response.status_code in (401, 403):
        raise GeminiError("auth_error", "Gemini API authentication failed. Verify your GEMINI_API_KEY.", 502)
    if response.status_code == 404:
        detail = _extract_error_detail(response)
        raise GeminiError("model_unavailable", f"Gemini model '{model}' is unavailable ({detail or 'not found'}).", 502)
    if response.status_code in (500, 502, 503, 504):
        detail = _extract_error_detail(response)
        status = 504 if response.status_code == 504 else 503
        raise GeminiError(
            "service_unavailable",
            f"Gemini API error ({response.status_code}): {detail or 'Service temporarily unavailable.'}",
            status,
        )
    if response.status_code >= 400:
        detail = _extract_error_detail(response)
        raise GeminiError("api_error", f"Gemini API error ({response.status_code}): {detail or 'Request failed.'}", 502)

    try:
        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            block_reason = (data.get("promptFeedback") or {}).get("blockReason")
            msg = f"Gemini API returned no candidates ({block_reason})." if block_reason else "Gemini API returned no candidates."
            raise GeminiError("empty_response", msg, 502)
        candidate = candidates[0]
        finish_reason = candidate.get("finishReason")
        parts = candidate.get("content", {}).get("parts") or []
        raw_text = "".join(part.get("text", "") for part in parts)
    except GeminiError:
        raise
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise GeminiError("invalid_response", "Unexpected response structure from Gemini API.", 502) from exc

    try:
        return _extract_json_payload(raw_text)
    except GeminiError as exc:
        if finish_reason == "MAX_TOKENS":
            raise GeminiError("invalid_json", "Gemini response was truncated before completing JSON.", 502) from exc
        raise


def call_gemini_json(
    prompt: str,
    system_instruction: str,
    temperature: float = 0.35,
) -> Any:
    """Invoke Google Gemini API with automatic fallback models and transient retry."""
    api_key, model_candidates, timeout = _get_gemini_settings()
    if api_key in PLACEHOLDER_KEYS:
        raise GeminiError(
            "missing_api_key",
            "Google Gemini API key is not configured. Please set GEMINI_API_KEY in your environment variables (or .env file).",
            503,
        )

    payload = {
        "system_instruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json",
        },
    }

    retry_candidates: list[str] = []
    last_error: GeminiError | None = None
    attempt_timeout = min(timeout, 25) if len(model_candidates) > 1 else timeout

    with httpx.Client(timeout=timeout) as client:
        for idx, model_name in enumerate(model_candidates):
            per_call_timeout = timeout if idx == len(model_candidates) - 1 else attempt_timeout
            try:
                return _invoke_model_json(client, model_name, api_key, payload, per_call_timeout)
            except GeminiError as exc:
                last_error = exc
                if exc.code in NON_RETRYABLE_CODES:
                    raise
                if exc.code == "model_unavailable":
                    continue
                if exc.code in RETRYABLE_ERROR_CODES:
                    retry_candidates.append(model_name)
                    continue
                raise

        if retry_candidates:
            time.sleep(1.0)
            for model_name in retry_candidates[:2]:
                try:
                    return _invoke_model_json(client, model_name, api_key, payload, timeout)
                except GeminiError as exc:
                    last_error = exc
                    if exc.code in NON_RETRYABLE_CODES:
                        raise

    raise last_error or GeminiError(
        "service_unavailable",
        "Gemini AI is temporarily unavailable across all configured models. Please retry shortly.",
        503,
    )
