"""Unified router for Groq with fallback logic and proper message structure."""

from typing import List, Optional, Dict

import requests

from config.settings import settings
from services.prompt_template import SYSTEM_PROMPT
from config.logger import get_logger

logger = get_logger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "mixtral-8x7b-32768",
    "gemma2-9b-8192",
]


def _call_groq(
    messages: List[Dict[str, str]],
    model: str,
    timeout: int,
    temperature: float = 0.3,
    max_tokens: int = 2048,
) -> str:
    """Call Groq API with proper message structure."""
    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    response = requests.post(
        GROQ_URL,
        headers=headers,
        json=payload,
        timeout=timeout,
    )
    response.raise_for_status()

    data = response.json()
    text = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()

    if not text:
        raise RuntimeError("Empty response from Groq API")

    return text


def generate_response(
    prompt: str,
    model_name: Optional[str] = None,
    timeout: int = 30,
    use_fallback: bool = True,
    system_prompt: Optional[str] = None,
) -> str:
    """
    Generate response using Groq with 70B → 8B fallback.

    Primary: llama-3.3-70b-versatile (20s timeout)
    Fallback: llama-3.1-8b-instant (10s timeout)

    Uses system + user message structure for better reasoning.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")

    if not settings.GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY not configured")

    sys_prompt = system_prompt or SYSTEM_PROMPT
    messages = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": prompt},
    ]

    primary_model = "llama-3.3-70b-versatile"
    fallback_model = "llama-3.1-8b-instant"

    if model_name and model_name in GROQ_MODELS:
        primary_model = model_name

    primary_timeout = timeout
    fallback_timeout = max(6, int(timeout / 2))

    try:
        return _call_groq(messages, primary_model, timeout=primary_timeout)
    except (requests.Timeout, requests.ConnectionError) as e:
        if use_fallback:
            logger.warning(f"Groq {primary_model} failed ({type(e).__name__}), falling back to {fallback_model}...")
            try:
                return _call_groq(messages, fallback_model, timeout=fallback_timeout)
            except requests.RequestException as exc:
                raise RuntimeError(f"All Groq models failed: {exc}")
        raise RuntimeError(f"Groq {primary_model} failed: {e}")