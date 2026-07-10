"""
ai_service.py
==============
Thin, well-typed wrapper around the OpenAI **Responses API**.

This module is the only place in the codebase that talks to OpenAI directly.
Everything else (routes, conversation storage) is decoupled from the SDK,
so swapping providers or SDK versions later only requires changes here
(Single Responsibility Principle / Dependency Inversion).

Responsibilities:
    - Build well-formed `input` payloads from conversation history
    - Stream tokens back to the caller as they arrive
    - Support plain-text (Markdown) and structured JSON output modes
    - Surface usage statistics (token counts) and timing information
    - Translate SDK exceptions into clear, loggable, user-safe errors
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Generator, Optional

from openai import APIConnectionError, APIError, APIStatusError, OpenAI, RateLimitError

from config import config
from utils import logger, trim_history

_client: Optional[OpenAI] = None


def get_client() -> OpenAI:
    """Lazily construct (and cache) the OpenAI SDK client."""
    global _client
    if _client is None:
        if not config.OPENAI_API_KEY:
            raise RuntimeError(
                "OPENAI_API_KEY is not configured. Copy .env.example to .env and set your key."
            )
        _client = OpenAI(api_key=config.OPENAI_API_KEY)
    return _client


class AIServiceError(Exception):
    """Raised when the AI provider cannot fulfil a request.

    `user_message` is safe to show directly in the UI; the original
    exception is preserved via `__cause__` for logging/debugging.
    """

    def __init__(self, user_message: str, status_code: int = 502):
        super().__init__(user_message)
        self.user_message = user_message
        self.status_code = status_code


@dataclass
class StreamEvent:
    """A single event yielded while streaming a model response."""

    type: str  # "delta" | "done" | "error"
    content: str = ""
    usage: Optional[dict[str, int]] = None
    elapsed_ms: Optional[int] = None
    model: Optional[str] = None
    message: Optional[str] = None


def _build_input(history: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Convert internal `{role, content}` history into Responses API input items."""
    return [{"role": item["role"], "content": item["content"]} for item in history]


def stream_chat_completion(
    history: list[dict[str, str]],
    system_prompt: str | None = None,
    temperature: float | None = None,
    model: str | None = None,
    max_output_tokens: int | None = None,
    json_mode: bool = False,
    stop_flag: Optional[Any] = None,
) -> Generator[StreamEvent, None, None]:
    """Stream a chat completion from the OpenAI Responses API.

    Yields `StreamEvent` objects:
        - one "delta" event per incremental chunk of text
        - a final "done" event carrying usage stats and total elapsed time
        - an "error" event (instead of raising) if something goes wrong
          mid-stream, so the caller can gracefully close the HTTP stream.

    `stop_flag`, if provided, is any object with a truthy `.is_set()` method
    (e.g. `threading.Event`). The loop checks it between chunks so a client
    can cooperatively cancel generation ("Stop generating" button).
    """
    client = get_client()
    resolved_model = model or config.OPENAI_MODEL
    resolved_temperature = config.OPENAI_TEMPERATURE if temperature is None else temperature
    resolved_max_tokens = max_output_tokens or config.OPENAI_MAX_OUTPUT_TOKENS
    resolved_system_prompt = system_prompt if system_prompt is not None else config.SYSTEM_PROMPT

    trimmed_history = trim_history(history)
    input_items = _build_input(trimmed_history)

    request_kwargs: dict[str, Any] = {
        "model": resolved_model,
        "input": input_items,
        "instructions": resolved_system_prompt,
        "temperature": resolved_temperature,
        "max_output_tokens": resolved_max_tokens,
    }

    if json_mode:
        # Structured JSON output — the model is constrained to emit valid JSON.
        request_kwargs["text"] = {"format": {"type": "json_object"}}

    start = time.perf_counter()
    accumulated_text = ""

    try:
        with client.responses.stream(**request_kwargs) as stream:
            for event in stream:
                if stop_flag is not None and getattr(stop_flag, "is_set", lambda: False)():
                    logger.info("Generation stopped by client request.")
                    stream.close()
                    break

                event_type = getattr(event, "type", "")

                if event_type == "response.output_text.delta":
                    delta = getattr(event, "delta", "") or ""
                    if delta:
                        accumulated_text += delta
                        yield StreamEvent(type="delta", content=delta)

                elif event_type == "response.error":
                    error_obj = getattr(event, "error", None)
                    message = getattr(error_obj, "message", "Unknown streaming error.")
                    logger.error("OpenAI stream error event: %s", message)
                    yield StreamEvent(type="error", message=message)
                    return

            # Attempt to retrieve the final aggregated response for usage stats.
            usage_dict: Optional[dict[str, int]] = None
            try:
                final_response = stream.get_final_response()
                usage = getattr(final_response, "usage", None)
                if usage is not None:
                    usage_dict = {
                        "input_tokens": getattr(usage, "input_tokens", 0) or 0,
                        "output_tokens": getattr(usage, "output_tokens", 0) or 0,
                        "total_tokens": getattr(usage, "total_tokens", 0) or 0,
                    }
                # Fall back to accumulated text if the SDK didn't surface it via deltas.
                if not accumulated_text:
                    accumulated_text = getattr(final_response, "output_text", "") or ""
            except Exception:  # noqa: BLE001
                logger.warning("Could not retrieve final response / usage stats.", exc_info=True)

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        yield StreamEvent(
            type="done",
            content=accumulated_text,
            usage=usage_dict,
            elapsed_ms=elapsed_ms,
            model=resolved_model,
        )

    except RateLimitError as exc:
        logger.error("OpenAI rate limit exceeded: %s", exc)
        yield StreamEvent(type="error", message="Rate limit exceeded. Please wait a moment and try again.")
    except APIConnectionError as exc:
        logger.error("OpenAI connection error: %s", exc)
        yield StreamEvent(type="error", message="Could not connect to the AI provider. Check your network connection.")
    except APIStatusError as exc:
        logger.error("OpenAI API status error (%s): %s", exc.status_code, exc)
        yield StreamEvent(type="error", message=f"AI provider returned an error ({exc.status_code}).")
    except APIError as exc:
        logger.error("OpenAI API error: %s", exc)
        yield StreamEvent(type="error", message="An unexpected error occurred while contacting the AI provider.")
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error during streaming completion.")
        yield StreamEvent(type="error", message="An unexpected server error occurred.")


def non_streaming_completion(
    history: list[dict[str, str]],
    system_prompt: str | None = None,
    temperature: float | None = None,
    model: str | None = None,
    max_output_tokens: int | None = None,
    json_mode: bool = False,
) -> dict[str, Any]:
    """Non-streaming variant, used for structured/JSON responses where the full
    payload is needed at once rather than incrementally.
    """
    client = get_client()
    resolved_model = model or config.OPENAI_MODEL
    resolved_temperature = config.OPENAI_TEMPERATURE if temperature is None else temperature
    resolved_max_tokens = max_output_tokens or config.OPENAI_MAX_OUTPUT_TOKENS
    resolved_system_prompt = system_prompt if system_prompt is not None else config.SYSTEM_PROMPT

    input_items = _build_input(trim_history(history))

    request_kwargs: dict[str, Any] = {
        "model": resolved_model,
        "input": input_items,
        "instructions": resolved_system_prompt,
        "temperature": resolved_temperature,
        "max_output_tokens": resolved_max_tokens,
    }
    if json_mode:
        request_kwargs["text"] = {"format": {"type": "json_object"}}

    start = time.perf_counter()
    try:
        response = client.responses.create(**request_kwargs)
    except (RateLimitError, APIConnectionError, APIStatusError, APIError) as exc:
        logger.error("OpenAI non-streaming request failed: %s", exc)
        raise AIServiceError("The AI provider could not fulfil this request. Please try again.") from exc

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    usage = getattr(response, "usage", None)
    usage_dict = None
    if usage is not None:
        usage_dict = {
            "input_tokens": getattr(usage, "input_tokens", 0) or 0,
            "output_tokens": getattr(usage, "output_tokens", 0) or 0,
            "total_tokens": getattr(usage, "total_tokens", 0) or 0,
        }

    return {
        "text": getattr(response, "output_text", "") or "",
        "usage": usage_dict,
        "elapsed_ms": elapsed_ms,
        "model": resolved_model,
    }
