"""A small async client for Memoria, built on the official mcp package."""

import json
import socket
import ssl
from typing import Any

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError, RequestTimeoutError

from .config import load_api_key, load_endpoint
from .errors import (
    MemoriaServerError,
    NoActionsError,
    RateLimitError,
    RefusedKeyError,
    RequestRefusedError,
)


class MemoriaClient:
    """Save, find and get receipts for memories.

    Each call opens its own short connection, so one client can be shared by many
    nodes. Connecting is free. Nothing is retried automatically, because repeating a
    save could store the memory twice and use another action.

    connect_timeout is how many seconds to wait for a connection, and answer_timeout is
    how many to wait for each answer.
    """

    def __init__(
        self,
        api_key: str | None = None,
        url: str | None = None,
        *,
        connect_timeout: float = 60,
        answer_timeout: float = 300,
    ):
        self._api_key = api_key.strip() if api_key and api_key.strip() else load_api_key()
        self._endpoint = load_endpoint(url)
        self._connect_timeout = connect_timeout
        self._answer_timeout = answer_timeout

    async def save_memory(
        self,
        note: str,
        reason: str,
        topic: str,
        *,
        confidence: str | None = None,
        source: str | None = None,
        project: str | None = None,
    ) -> dict[str, Any]:
        """Save a memory. Uses 1 action, or 2 if the note is over 1,000 characters."""
        result = await self._call(
            "save_memory",
            note=note,
            reason=reason,
            topic=topic,
            confidence=confidence,
            source=source,
            project=project,
        )
        return _data(result)

    async def find_memory(
        self,
        query: str,
        *,
        topic: str | None = None,
        limit: int | None = None,
        project: str | None = None,
    ) -> list[dict[str, Any]]:
        """Search memories, best match first. Uses 1 action, even if nothing is found."""
        result = await self._call(
            "find_memory", query=query, topic=topic, limit=limit, project=project
        )
        return _data(result)

    async def get_receipt(self, memory_id: str) -> str:
        """Return a memory's receipt as the exact JSON text Memoria sent. Free."""
        text = _text(await self._call("get_receipt", memory_id=memory_id))
        try:
            json.loads(text)
        except ValueError:
            raise MemoriaServerError("Memoria sent a receipt that is not valid JSON.") from None
        return text

    async def _call(self, tool: str, **arguments: Any) -> Any:
        arguments = {name: value for name, value in arguments.items() if value is not None}
        result = None
        sent = False
        failed: httpx2.Response | None = None

        async def watch(response: httpx2.Response) -> None:
            # mcp hides the HTTP status of a refused request, so note it here.
            nonlocal failed
            if response.request.method == "POST" and response.status_code >= 400:
                failed = failed or response

        # Errors are translated after the connection closes. Raised inside it, they
        # would reach the caller wrapped in an ExceptionGroup.
        try:
            async with httpx2.AsyncClient(
                headers={"Authorization": f"Bearer {self._api_key}"},
                timeout=httpx2.Timeout(self._connect_timeout, read=self._answer_timeout),
                event_hooks={"response": [watch]},
            ) as http:
                async with streamable_http_client(self._endpoint, http_client=http) as (
                    read,
                    write,
                ):
                    async with ClientSession(
                        read, write, read_timeout_seconds=self._answer_timeout
                    ) as session:
                        await session.initialize()
                        sent = True
                        result = await session.call_tool(tool, arguments)
        except Exception as error:
            # If the answer arrived and only closing the connection failed, keep the answer.
            if result is None:
                reason = _reason(error).replace(self._api_key, "[hidden key]")
                raise _connection_error(tool, failed, reason, sent) from None

        if result.is_error:
            raise self._tool_error(tool, _text(result))
        return result

    def _tool_error(self, tool: str, message: str) -> Exception:
        message = message.removeprefix(f"Error executing tool {tool}: ")
        message = message.replace(self._api_key, "[hidden key]")
        if "out of Memoria actions" in message:
            return NoActionsError(message)
        return RequestRefusedError(message or f"Memoria refused {tool} without saying why.")


def _connection_error(
    tool: str, failed: httpx2.Response | None, reason: str, sent: bool
) -> Exception:
    status = failed.status_code if failed is not None else None
    if status == 401:
        return RefusedKeyError(
            "Memoria refused the API key. Check MEMORIA_API_KEY or ~/.memoria/config.json. "
            "Ten wrong tries lock your address out for 10 minutes."
        )
    if status == 429:
        wait = failed.headers.get("retry-after")
        return RateLimitError(
            f"Too many requests. Try again in {wait} seconds."
            if wait
            else "Too many requests. Try again in a few minutes."
        )
    message = (
        f"Memoria had a problem (HTTP {status})."
        if status
        else f"Could not get an answer from Memoria. Reason: {reason}."
    )
    if tool == "save_memory":
        message += (
            " The memory may still have been saved, so check before saving again."
            if sent
            else " It failed before the save was sent, so nothing was saved."
        )
    return MemoriaServerError(message)


def _causes(error: BaseException | None) -> list[BaseException]:
    """List an error, the errors grouped inside it, and what caused them."""
    if error is None:
        return []
    found = [error]
    if isinstance(error, BaseExceptionGroup):
        for inner in error.exceptions:
            found += _causes(inner)
    return found + _causes(error.__cause__ or error.__context__)


def _reason(error: Exception) -> str:
    """Say in a few words what went wrong.

    Only messages known to be safe are quoted. Others could repeat a request header,
    so just the error's type is shown.
    """
    errors = _causes(error)

    def first(*kinds: type[BaseException]) -> BaseException | None:
        return next((e for e in errors if isinstance(e, kinds)), None)

    if found := first(socket.gaierror):
        return f"DNS lookup failed ({found})"
    if found := first(ssl.SSLError):
        return f"TLS failed ({found})"
    if first(httpx2.ConnectTimeout):
        return "timeout while connecting"
    if first(httpx2.TimeoutException, RequestTimeoutError):
        return "timeout while waiting for an answer"
    if found := first(httpx2.ConnectError):
        return f"connection failed ({found})"
    if found := first(httpx2.TransportError):
        return f"network error ({type(found).__name__})"
    if found := first(MCPError):
        return f"MCP error ({found})"
    kinds = [type(e).__name__ for e in errors if not isinstance(e, BaseExceptionGroup)]
    return f"unexpected error ({kinds[0] if kinds else type(error).__name__})"


def _text(result: Any) -> str:
    return "\n".join(block.text for block in result.content if getattr(block, "text", None))


def _data(result: Any) -> Any:
    """Read an answer. Memoria sends lists as structured data, and single items as JSON text."""
    data = result.structured_content
    if data is None:
        try:
            data = json.loads(_text(result))
        except ValueError:
            raise MemoriaServerError(
                "Memoria answered in an unexpected format. If this was a save, it may have "
                "worked, so check before saving again."
            ) from None
    # MCP wraps lists as {"result": [...]}.
    return data["result"] if isinstance(data, dict) and set(data) == {"result"} else data
