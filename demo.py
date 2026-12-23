"""Try Memoria with LangGraph. No LLM key needed.

python demo.py save                  save the demo memory (1 action)
python demo.py recall                find it again, in a new process (1 action)
python demo.py shared                find a memory another AI tool saved (1 action)
python demo.py receipt <memory_id>   write its receipt to receipt.json (free)
"""

import argparse
import asyncio
import sys
from pathlib import Path

from langgraph.graph import END, START, StateGraph

from memoria_langgraph import (
    MemoriaClient,
    MemoriaError,
    MemoriaState,
    make_recall_node,
    make_remember_node,
)

DEMO_MEMORY = {
    "note": "Check who controls the upgrade key before using a protocol.",
    "reason": "An upgradeable contract can change after you deposit.",
    "topic": "research/risk",
}
DEMO_QUESTION = "What should I check before using a protocol?"

# Saved from Claude Code, on the same Memoria account.
SHARED_QUESTION = "What do we check before sharing a token link?"
SHARED_TOPIC = "research/safety"


async def save(client: MemoriaClient) -> None:
    graph = (
        StateGraph(MemoriaState)
        .add_node("remember", make_remember_node(client))
        .add_edge(START, "remember")
        .add_edge("remember", END)
        .compile()
    )
    result = await graph.ainvoke({"memory_to_save": DEMO_MEMORY})
    print(f"Saved: {result['saved_memory']['memory_id']}")


async def recall(client: MemoriaClient, question: str, topic: str) -> None:
    graph = (
        StateGraph(MemoriaState)
        .add_node("recall", make_recall_node(client, topic=topic))
        .add_edge(START, "recall")
        .add_edge("recall", END)
        .compile()
    )
    result = await graph.ainvoke({"memory_query": question})
    print(f"Question: {question}")
    print(f"Found: {len(result['memories'])}")
    for memory in result["memories"]:
        print(f"\n{memory['memory_id']} ({memory['verification']})")
        print(f"  Note:   {memory['note']}")
        print(f"  Reason: {memory['reason']}")
        print(f"  Topic:  {memory['topic']}")


async def receipt(client: MemoriaClient, memory_id: str) -> None:
    text = await client.get_receipt(memory_id)
    # Writing bytes keeps the JSON exactly as sent: UTF-8, no BOM, no changed line endings.
    Path("receipt.json").write_bytes(text.encode("utf-8"))
    print("Wrote receipt.json")


def main() -> int:
    parser = argparse.ArgumentParser(description="Try Memoria with LangGraph.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("save", help="save the demo memory (1 action)")
    commands.add_parser("recall", help="find the demo memory (1 action)")
    shared_parser = commands.add_parser(
        "shared", help="find a memory another AI tool saved (1 action)"
    )
    shared_parser.add_argument("--question", default=SHARED_QUESTION)
    shared_parser.add_argument("--topic", default=SHARED_TOPIC)
    receipt_parser = commands.add_parser("receipt", help="write receipt.json (free)")
    receipt_parser.add_argument("memory_id")
    args = parser.parse_args()

    # Memories can hold any language; older Windows consoles cannot print them all.
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
    try:
        client = MemoriaClient()
        if args.command == "save":
            asyncio.run(save(client))
        elif args.command == "recall":
            asyncio.run(recall(client, DEMO_QUESTION, DEMO_MEMORY["topic"]))
        elif args.command == "shared":
            asyncio.run(recall(client, args.question, args.topic))
        else:
            asyncio.run(receipt(client, args.memory_id))
    except MemoriaError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
