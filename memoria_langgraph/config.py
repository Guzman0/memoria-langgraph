"""Find the Memoria API key and address. The key is never printed or logged here."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from .errors import MemoriaError, MissingKeyError

DEFAULT_URL = "https://www.memoriaagent.site"


def load_api_key() -> str:
    """Return MEMORIA_API_KEY, or else "apiKey" from ~/.memoria/config.json."""
    key = os.environ.get("MEMORIA_API_KEY", "").strip()
    if key:
        return key

    path = Path.home() / ".memoria" / "config.json"
    try:
        # utf-8-sig also accepts files that Windows tools saved with a BOM.
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        config = {}
    except (OSError, ValueError):
        # "from None" matters: the original error can hold the file's text, key included.
        raise MissingKeyError(
            f"Could not read {path}. Fix the file, or set MEMORIA_API_KEY instead."
        ) from None

    key = config.get("apiKey") if isinstance(config, dict) else None
    if isinstance(key, str) and key.strip():
        return key.strip()
    raise MissingKeyError(
        f'No Memoria API key found. Set MEMORIA_API_KEY, or put "apiKey" in {path}. '
        f"Get a key at {DEFAULT_URL}"
    )


def load_endpoint(url: str | None = None) -> str:
    """Return the full MCP address, built from url, MEMORIA_URL or the public server."""
    base = (url or os.environ.get("MEMORIA_URL", "").strip() or DEFAULT_URL).rstrip("/")
    parts = urlsplit(base)
    local = parts.hostname in ("127.0.0.1", "localhost", "::1")
    if parts.scheme != "https" and not (parts.scheme == "http" and local):
        raise MemoriaError("The Memoria address must start with https:// to protect your key.")
    return base if base.endswith("/mcp") else base + "/mcp"
