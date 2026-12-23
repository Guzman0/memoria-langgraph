"""A pretend Memoria on this computer. It uses real MCP over HTTP but costs nothing.

Tool names, arguments, result shapes and error texts follow Memoria's server.py.
"""

import asyncio
import socket
import threading
import time

import uvicorn
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from starlette.responses import JSONResponse

GOOD_KEY = "mem_fake_good"
EMPTY_KEY = "mem_fake_empty"
BUSY_KEY = "mem_fake_busy"
BROKEN_KEY = "mem_fake_broken"


class FakeMemoria:
    def __init__(self):
        self.memories: list[dict] = []
        self.calls: list[tuple[str, dict]] = []
        self.delay = 0.0
        self.receipt = {"type": "memoria-receipt", "note": "caf\u00e9 \u2713"}

        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self._server = uvicorn.Server(
            uvicorn.Config(self._app(), host="127.0.0.1", port=self.port, log_level="error")
        )
        self._thread = threading.Thread(target=self._server.run, daemon=True)

    def start(self):
        self._thread.start()
        deadline = time.monotonic() + 20
        while not self._server.started:
            if time.monotonic() > deadline or not self._thread.is_alive():
                raise RuntimeError("The fake Memoria did not start.")
            time.sleep(0.02)

    def stop(self):
        self._server.should_exit = True
        self._thread.join(timeout=10)

    def _charge(self, ctx: Context):
        if ctx.headers["authorization"] == f"Bearer {EMPTY_KEY}":
            raise ToolError(
                "This account is out of Memoria actions (balance: 0; this call needs 1)."
            )

    def _app(self):
        mcp = MCPServer("fake-memoria")

        @mcp.tool()
        async def save_memory(
            note: str,
            reason: str,
            topic: str,
            ctx: Context,
            confidence: str = "medium",
            source: str | None = None,
            project: str | None = None,
        ) -> dict:
            self._charge(ctx)
            self.calls.append(("save_memory", {"note": note, "reason": reason, "topic": topic}))
            memory = {
                "memory_id": f"mem-{len(self.memories) + 1:08x}",
                "note": note,
                "reason": reason,
                "topic": topic,
                "confidence": confidence,
                "verification": "verified",
            }
            self.memories.append(memory)
            return memory

        @mcp.tool()
        async def find_memory(
            query: str,
            ctx: Context,
            topic: str | None = None,
            limit: int = 5,
            project: str | None = None,
        ) -> list[dict]:
            self._charge(ctx)
            self.calls.append(("find_memory", {"query": query, "topic": topic, "limit": limit}))
            await asyncio.sleep(self.delay)
            return [m for m in self.memories if topic is None or topic in m["topic"]][:limit]

        @mcp.tool()
        async def get_receipt(memory_id: str, ctx: Context, version: int | None = None) -> dict:
            self.calls.append(("get_receipt", {"memory_id": memory_id}))
            if memory_id not in [m["memory_id"] for m in self.memories]:
                raise ToolError(
                    f"No memory with ID '{memory_id}'. Use find_memory to look it up."
                )
            return {**self.receipt, "memory_id": memory_id}

        app = mcp.streamable_http_app()

        async def gate(scope, receive, send):
            if scope["type"] == "http":
                key = dict(scope["headers"]).get(b"authorization", b"").decode()
                key = key.removeprefix("Bearer ")
                refusal = None
                if key == BUSY_KEY:
                    refusal = JSONResponse({}, 429, headers={"Retry-After": "7"})
                elif key == BROKEN_KEY:
                    refusal = JSONResponse({}, 503)
                elif key not in (GOOD_KEY, EMPTY_KEY):
                    refusal = JSONResponse({"error": "unauthorized"}, 401)
                if refusal:
                    return await refusal(scope, receive, send)
            await app(scope, receive, send)

        return gate
