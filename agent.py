"""The same LangGraph agent, without Memoria and then with it.

python agent.py      1 Memoria action, and 2 short replies from Claude Code

The agent is asked to announce a token link. Its team has a rule about that, but the rule is
only in Memoria: it was saved from Claude Code, and nothing in this file repeats it.
The token is made up, and nothing is really posted.
"""

import argparse
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable

from langgraph.graph import END, START, StateGraph

from demo import SHARED_QUESTION, SHARED_TOPIC
from memoria_langgraph import MemoriaClient, MemoriaError, MemoriaState, make_recall_node

REQUEST = "Announce that the DEMO token page is live: https://example.com/demo-token"

PROMPT = """You write posts for a crypto community channel. You follow your team's rules.

Team rules you know:
{rules}

Request: {request}

If a team rule must be met before this post can go out, reply with HOLD: and what has to
happen first. Otherwise, reply with POST: and the post, in at most 30 words."""


class ModelError(Exception):
    """The language model gave no usable answer."""


class AgentState(MemoriaState):
    request: str
    reply: str
    outcome: str


def ask_claude_code(prompt: str) -> str:
    """Ask the Claude Code you are signed in to, with no tools, MCP servers or custom instructions.

    Claude Code may itself be connected to Memoria. Without these limits, the run "without
    Memoria" could look the rule up.
    """
    program = shutil.which("claude")
    if not program:
        raise ModelError("Claude Code was not found. Install it and sign in first.")
    command = [program, "-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence"]
    command += ["--tools", ""]
    environment = {k: v for k, v in os.environ.items() if not k.startswith("MEMORIA_")}
    # An empty folder, so no CLAUDE.md or project memory is read.
    with tempfile.TemporaryDirectory() as folder:
        try:
            result = subprocess.run(
                command,
                input=prompt,
                cwd=folder,
                env=environment,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
            )
        except subprocess.TimeoutExpired:
            raise ModelError("Claude Code did not answer within 3 minutes.") from None
    if result.returncode != 0:
        raise ModelError(f"Claude Code failed: {(result.stderr or result.stdout).strip()}")
    return result.stdout.strip()


def build_agent(model: Callable[[str], str], client: MemoriaClient | None, topic: str):
    """Build the agent. With no client, it has no recall node. Nothing else differs."""

    async def write(state: AgentState) -> dict:
        # Only memories whose signature Memoria checked may become rules.
        notes = [
            f"- {memory['note']} ({memory['reason']})"
            for memory in state.get("memories", [])
            if memory["verification"] == "verified"
        ]
        prompt = PROMPT.format(rules="\n".join(notes) or "None.", request=state["request"])
        return {"reply": await asyncio.to_thread(model, prompt)}

    def choose(state: AgentState) -> str:
        reply = state["reply"].lstrip("*# ").upper()
        for word in ("HOLD", "POST"):
            if reply.startswith(word):
                return word.lower()
        raise ModelError(f"The reply starts with neither POST nor HOLD: {state['reply']}")

    graph = (
        StateGraph(AgentState)
        .add_node("write", write)
        .add_node("post", lambda state: {"outcome": "the link would go out"})
        .add_node("hold", lambda state: {"outcome": "the link is held back"})
        .add_conditional_edges("write", choose, ["post", "hold"])
        .add_edge("post", END)
        .add_edge("hold", END)
    )
    if client:
        graph.add_node("recall", make_recall_node(client, topic=topic))
        graph.add_edge(START, "recall")
        graph.add_edge("recall", "write")
    else:
        graph.add_edge(START, "write")
    return graph.compile()


async def compare(client: MemoriaClient, model: Callable[[str], str], question: str, topic: str):
    """Run the agent without Memoria, then with it, and print both."""
    print(f"Request: {REQUEST}")
    for title, memoria in (("Without Memoria", None), ("With Memoria", client)):
        agent = build_agent(model, memoria, topic)
        result = await agent.ainvoke({"request": REQUEST, "memory_query": question})
        print(f"\n{title}")
        if memoria:
            found = [f"{m['memory_id']} ({m['verification']})" for m in result["memories"]]
            print(f"  Found:   {', '.join(found) or 'nothing'}")
        print("  Reply:   " + result["reply"].replace("\n", "\n           "))
        print(f"  Outcome: {result['outcome']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare an agent without and with Memoria.")
    parser.add_argument("--question", default=SHARED_QUESTION, help="what to ask Memoria")
    parser.add_argument("--topic", default=SHARED_TOPIC, help="the topic of your saved rule")
    args = parser.parse_args()

    # Replies can hold emoji; older Windows consoles cannot print them all.
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    try:
        asyncio.run(compare(MemoriaClient(), ask_claude_code, args.question, args.topic))
    except (MemoriaError, ModelError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
