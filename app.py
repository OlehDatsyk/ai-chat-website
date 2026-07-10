"""
app.py
======
Flask application entrypoint.

Wires together configuration, the conversation store, and the AI service
behind a small, well-documented REST + Server-Sent-Events (SSE) API
consumed by the vanilla-JS frontend in `static/js/`.

Run locally with:
    flask --app app run --debug
or:
    python app.py
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from typing import Any

from flask import Flask, Response, render_template, request, stream_with_context

import ai_service
from ai_service import AIServiceError
from config import config
from conversation import store
from utils import (
    error_response,
    estimate_tokens,
    logger,
    pygments_css,
    render_markdown,
    success_response,
)

app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["SECRET_KEY"] = config.SECRET_KEY
app.config["JSON_SORT_KEYS"] = False

# In-memory registry of active generation "stop" flags, keyed by stream_id.
# A threading.Event is set() when the client requests cancellation; the
# streaming generator in ai_service checks it between chunks.
_active_streams: dict[str, threading.Event] = {}
_active_streams_lock = threading.Lock()


def _register_stream() -> tuple[str, threading.Event]:
    stream_id = uuid.uuid4().hex
    event = threading.Event()
    with _active_streams_lock:
        _active_streams[stream_id] = event
    return stream_id, event


def _unregister_stream(stream_id: str) -> None:
    with _active_streams_lock:
        _active_streams.pop(stream_id, None)


# ---------------------------------------------------------------------------
# Startup diagnostics
# ---------------------------------------------------------------------------

_config_problems = config.validate()
if _config_problems:
    for problem in _config_problems:
        logger.warning("Configuration warning: %s", problem)


# ---------------------------------------------------------------------------
# Page routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Render the single-page chat UI."""
    return render_template(
        "index.html",
        default_model=config.OPENAI_MODEL,
        default_temperature=config.OPENAI_TEMPERATURE,
    )


@app.route("/static/css/pygments.css")
def pygments_stylesheet():
    """Serve the Pygments-generated CSS for server-rendered code highlighting."""
    return Response(pygments_css("monokai"), mimetype="text/css")


# ---------------------------------------------------------------------------
# Conversation CRUD API
# ---------------------------------------------------------------------------

@app.get("/api/conversations")
def list_conversations():
    return success_response(store.list_conversations())


@app.post("/api/conversations")
def create_conversation():
    body = request.get_json(silent=True) or {}
    title = (body.get("title") or "New Conversation").strip()[:120]
    conv = store.create_conversation(title=title)
    return success_response(conv.to_dict())


@app.get("/api/conversations/<conversation_id>")
def get_conversation(conversation_id: str):
    conv = store.get_conversation(conversation_id)
    if not conv:
        return error_response("Conversation not found.", 404)
    return success_response(conv.to_dict())


@app.put("/api/conversations/<conversation_id>")
def rename_conversation(conversation_id: str):
    body = request.get_json(silent=True) or {}
    new_title = (body.get("title") or "").strip()
    if not new_title:
        return error_response("A non-empty 'title' is required.", 422)
    conv = store.rename_conversation(conversation_id, new_title)
    if not conv:
        return error_response("Conversation not found.", 404)
    return success_response(conv.to_dict())


@app.delete("/api/conversations/<conversation_id>")
def delete_conversation(conversation_id: str):
    deleted = store.delete_conversation(conversation_id)
    if not deleted:
        return error_response("Conversation not found.", 404)
    return success_response({"id": conversation_id, "deleted": True})


@app.post("/api/conversations/<conversation_id>/clear")
def clear_conversation(conversation_id: str):
    conv = store.clear_conversation(conversation_id)
    if not conv:
        return error_response("Conversation not found.", 404)
    return success_response(conv.to_dict())


# ---------------------------------------------------------------------------
# Markdown rendering (server-side, Pygments-backed)
# ---------------------------------------------------------------------------

@app.post("/api/render_markdown")
def render_markdown_route():
    body = request.get_json(silent=True) or {}
    text = body.get("text", "")
    if not isinstance(text, str):
        return error_response("'text' must be a string.", 422)
    html = render_markdown(text)
    return success_response({"html": html})


# ---------------------------------------------------------------------------
# Chat streaming API (Server-Sent Events)
# ---------------------------------------------------------------------------

def _sse_pack(event: str, data: dict[str, Any]) -> str:
    """Format a payload as a Server-Sent Events message."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _generate_stream(conversation_id: str, stream_id: str, stop_event: threading.Event, json_mode: bool):
    """Generator driving the SSE response body for a single chat turn."""
    conv = store.get_conversation(conversation_id)
    if not conv:
        yield _sse_pack("error", {"message": "Conversation not found."})
        yield _sse_pack("close", {})
        return

    history = store.history_for_model(conversation_id)

    yield _sse_pack("start", {"stream_id": stream_id})

    full_text = ""
    usage: dict[str, int] | None = None
    elapsed_ms = 0
    model_used = conv.system_prompt and config.OPENAI_MODEL or config.OPENAI_MODEL
    had_error = False

    try:
        for event in ai_service.stream_chat_completion(
            history=history,
            system_prompt=conv.system_prompt,
            temperature=conv.temperature,
            json_mode=json_mode,
            stop_flag=stop_event,
        ):
            if event.type == "delta":
                full_text += event.content
                yield _sse_pack("delta", {"content": event.content})
            elif event.type == "done":
                usage = event.usage
                elapsed_ms = event.elapsed_ms or 0
                model_used = event.model or model_used
                if not full_text:
                    full_text = event.content
            elif event.type == "error":
                had_error = True
                yield _sse_pack("error", {"message": event.message or "Generation failed."})
    finally:
        _unregister_stream(stream_id)

    stopped_early = stop_event.is_set()

    if full_text.strip():
        store.add_message(
            conversation_id,
            role="assistant",
            content=full_text,
            tokens=(usage or {}).get("output_tokens") if usage else estimate_tokens(full_text),
            elapsed_ms=elapsed_ms,
            model=model_used,
            error=had_error and not full_text,
        )

    yield _sse_pack(
        "done",
        {
            "usage": usage,
            "elapsed_ms": elapsed_ms,
            "model": model_used,
            "stopped": stopped_early,
            "content": full_text,
        },
    )
    yield _sse_pack("close", {})


@app.post("/api/chat")
def chat():
    """Start a streaming chat turn.

    Body: { conversation_id?: str, message: str, json_mode?: bool }

    Returns a `text/event-stream` response. Events emitted:
        start  -> { stream_id }              (client uses this id to call /api/chat/stop)
        delta  -> { content }                 (incremental text chunk)
        error  -> { message }                 (non-fatal or fatal error message)
        done   -> { usage, elapsed_ms, model, stopped, content }
        close  -> {}                          (always sent last)
    """
    body = request.get_json(silent=True) or {}
    message = (body.get("message") or "").strip()
    conversation_id = body.get("conversation_id")
    json_mode = bool(body.get("json_mode", False))

    if not message:
        return error_response("'message' is required and cannot be empty.", 422)

    if len(message) > 20000:
        return error_response("Message is too long (max 20,000 characters).", 422)

    conv = store.get_or_create(conversation_id)
    store.add_message(conv.id, role="user", content=message)

    stream_id, stop_event = _register_stream()

    response = Response(
        stream_with_context(_generate_stream(conv.id, stream_id, stop_event, json_mode)),
        mimetype="text/event-stream",
    )
    response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Accel-Buffering"] = "no"
    response.headers["X-Stream-Id"] = stream_id
    response.headers["X-Conversation-Id"] = conv.id
    return response


@app.post("/api/chat/regenerate")
def regenerate():
    """Regenerate the last assistant response for a conversation.

    Body: { conversation_id: str, json_mode?: bool }
    Removes the last assistant message (if any) and re-streams a fresh
    completion for the existing final user message.
    """
    body = request.get_json(silent=True) or {}
    conversation_id = body.get("conversation_id")
    json_mode = bool(body.get("json_mode", False))

    if not conversation_id:
        return error_response("'conversation_id' is required.", 422)

    conv = store.get_conversation(conversation_id)
    if not conv:
        return error_response("Conversation not found.", 404)

    store.remove_last_assistant_message(conversation_id)

    if not store.get_last_user_message(conversation_id):
        return error_response("No prior user message to regenerate a response for.", 422)

    stream_id, stop_event = _register_stream()

    response = Response(
        stream_with_context(_generate_stream(conversation_id, stream_id, stop_event, json_mode)),
        mimetype="text/event-stream",
    )
    response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Accel-Buffering"] = "no"
    response.headers["X-Stream-Id"] = stream_id
    response.headers["X-Conversation-Id"] = conversation_id
    return response


@app.post("/api/chat/stop")
def stop_generation():
    """Cooperatively cancel an in-flight generation.

    Body: { stream_id: str }
    """
    body = request.get_json(silent=True) or {}
    stream_id = body.get("stream_id")
    if not stream_id:
        return error_response("'stream_id' is required.", 422)

    with _active_streams_lock:
        event = _active_streams.get(stream_id)

    if not event:
        return error_response("No active stream with that id (it may have already finished).", 404)

    event.set()
    logger.info("Stop requested for stream %s", stream_id)
    return success_response({"stream_id": stream_id, "stopping": True})


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    problems = config.validate()
    return success_response(
        {
            "status": "ok" if not problems else "degraded",
            "problems": problems,
            "model": config.OPENAI_MODEL,
            "time": time.time(),
        }
    )


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(AIServiceError)
def handle_ai_service_error(exc: AIServiceError):
    return error_response(exc.user_message, exc.status_code)


@app.errorhandler(404)
def handle_404(_exc):
    if request.path.startswith("/api/"):
        return error_response("Resource not found.", 404)
    return render_template("index.html", default_model=config.OPENAI_MODEL, default_temperature=config.OPENAI_TEMPERATURE), 404


@app.errorhandler(500)
def handle_500(exc):
    logger.exception("Unhandled server error: %s", exc)
    return error_response("An unexpected server error occurred.", 500)


if __name__ == "__main__":
    problems = config.validate()
    if problems:
        print("\n⚠  Configuration warnings:")
        for p in problems:
            print(f"   - {p}")
        print()
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
