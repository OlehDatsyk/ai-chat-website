"""
utils.py
========
Shared utility functions used across the application:

- Structured logging setup
- Markdown -> HTML rendering (with Pygments syntax highlighting)
- Conversation history trimming / context-window management
- Lightweight token estimation
- Timing decorator for measuring response latency
- Common error-response helpers
"""

from __future__ import annotations

import functools
import html
import logging
import re
import time
from logging.handlers import RotatingFileHandler
from typing import Any, Callable, TypeVar

import markdown as md
from flask import jsonify
from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor
from markdown.util import AMP_SUBSTITUTE
from pygments.formatters import HtmlFormatter

from config import config

F = TypeVar("F", bound=Callable[..., Any])

_LOGGER_NAME = "ai_chat_website"


def setup_logging() -> logging.Logger:
    """Configure and return the application-wide logger.

    Logs to both stdout (for `flask run` / terminal visibility) and a
    rotating file handler (for persistence across restarts).
    """
    logger = logging.getLogger(_LOGGER_NAME)

    if logger.handlers:
        # Already configured (e.g. reloader re-import) - avoid duplicate handlers.
        return logger

    level = getattr(logging, config.LOG_LEVEL.upper(), logging.INFO)
    logger.setLevel(level)

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    try:
        file_handler = RotatingFileHandler(
            config.LOG_FILE, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
    except OSError:
        # File logging is best-effort; console logging still works.
        logger.warning("Could not open log file at %s - file logging disabled.", config.LOG_FILE)

    logger.propagate = False
    return logger


logger = setup_logging()


# --------------------------------------------------------------------------
# Markdown / syntax highlighting
# --------------------------------------------------------------------------

# Model replies (and anything pasted into a prompt that the model repeats)
# are untrusted, and the browser inserts the rendered HTML with innerHTML.
_SAFE_URL_SCHEMES = {"http", "https", "mailto"}
_ALLOWED_ATTRIBUTES = {"id", "class", "href", "src", "alt", "title", "start"}
_TABLE_ALIGN_STYLE = re.compile(r"text-align: (left|right|center);?")


def is_safe_url(url: str) -> bool:
    """True for relative URLs and http(s)/mailto links; False for javascript:, data: and the like."""
    plain = html.unescape(url.replace(AMP_SUBSTITUTE, "&"))
    plain = re.sub(r"[\x00-\x20\x7f]", "", plain).lower()  # browsers ignore these inside a scheme
    scheme = re.match(r"([a-z][a-z0-9+.\-]*):", plain)
    return scheme is None or scheme.group(1) in _SAFE_URL_SCHEMES


class _SafeAttributes(Treeprocessor):
    """Keep only harmless attributes: no on* handlers or styles (attr_list
    lets Markdown set any attribute) and no script URLs in links or images."""

    def run(self, root):
        for element in root.iter():
            for name, value in list(element.attrib.items()):
                if name in ("href", "src"):
                    keep = is_safe_url(value)
                elif name == "style":  # the tables extension aligns columns this way
                    keep = element.tag in ("th", "td") and bool(_TABLE_ALIGN_STYLE.fullmatch(value))
                else:
                    keep = name in _ALLOWED_ATTRIBUTES
                if not keep:
                    del element.attrib[name]


class _SafeMarkdown(Extension):
    """Show raw HTML as text instead of passing it through, and clean attributes."""

    def extendMarkdown(self, md_instance):
        md_instance.preprocessors.deregister("html_block")
        md_instance.inlinePatterns.deregister("html")
        # After every other treeprocessor, including attr_list and unescape.
        md_instance.treeprocessors.register(_SafeAttributes(md_instance), "safe_attributes", -1)


_MD_EXTENSIONS = [
    _SafeMarkdown(),
    "fenced_code",
    "codehilite",
    "tables",
    "nl2br",
    "sane_lists",
    "toc",
    "attr_list",
]

_MD_EXTENSION_CONFIGS = {
    "codehilite": {
        "guess_lang": False,
        "css_class": "codehilite",
        "noclasses": False,
    }
}


def render_markdown(text: str) -> str:
    """Render raw Markdown text to safe HTML with Pygments code highlighting.

    Uses the `markdown` library with the `codehilite` extension, which delegates
    fenced-code-block highlighting to Pygments. The resulting HTML uses CSS
    classes (see `pygments_css()`), not inline styles, so the theme is
    controlled centrally in static/css/style.css.
    """
    if not text:
        return ""
    try:
        return md.markdown(
            text,
            extensions=_MD_EXTENSIONS,
            extension_configs=_MD_EXTENSION_CONFIGS,
            output_format="html",
        )
    except Exception:  # noqa: BLE001 - rendering must never crash the request
        logger.exception("Markdown rendering failed; falling back to escaped plain text.")
        import html

        return f"<pre>{html.escape(text)}</pre>"


@functools.lru_cache(maxsize=1)
def pygments_css(style: str = "monokai") -> str:
    """Return the Pygments CSS for the given style, cached for the process lifetime."""
    formatter = HtmlFormatter(style=style, cssclass="codehilite")
    return formatter.get_style_defs(".codehilite")


# --------------------------------------------------------------------------
# Context window management
# --------------------------------------------------------------------------

def trim_history(messages: list[dict], max_messages: int | None = None) -> list[dict]:
    """Return the most recent `max_messages` messages, preserving order.

    A simple, predictable strategy for keeping requests within the model's
    context window without needing a tokenizer dependency. For production
    workloads with very long conversations, consider swapping this for a
    proper token-based truncation using `tiktoken`.
    """
    limit = max_messages if max_messages is not None else config.MAX_HISTORY_MESSAGES
    if limit <= 0 or len(messages) <= limit:
        return messages
    return messages[-limit:]


def estimate_tokens(text: str) -> int:
    """Very rough token estimate (~4 characters per token) for UI display purposes only.

    This is NOT used for billing or context-window enforcement - the OpenAI
    API returns authoritative token usage figures, which take priority
    wherever available.
    """
    if not text:
        return 0
    return max(1, round(len(text) / 4))


# --------------------------------------------------------------------------
# Misc helpers
# --------------------------------------------------------------------------

def timed(func: F) -> F:
    """Decorator that logs and returns the wall-clock execution time of a function.

    The wrapped function's return value is unchanged; timing is only logged,
    not injected into the return value (routes that need elapsed time for the
    client should measure it explicitly and include it in the JSON payload).
    """

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - start
            logger.debug("%s took %.3fs", func.__name__, elapsed)

    return wrapper  # type: ignore[return-value]


def error_response(message: str, status_code: int = 400, **extra: Any):
    """Build a consistent JSON error payload + Flask response tuple."""
    payload = {"error": True, "message": message}
    payload.update(extra)
    logger.warning("Error response [%s]: %s", status_code, message)
    return jsonify(payload), status_code


def success_response(data: Any = None, **extra: Any):
    """Build a consistent JSON success payload."""
    payload: dict[str, Any] = {"error": False}
    if data is not None:
        payload["data"] = data
    payload.update(extra)
    return jsonify(payload)
