"""Two reusable LangGraph nodes: recall and remember."""

from typing import Any, NotRequired, TypedDict

from .client import MemoriaClient


class MemoryToSave(TypedDict):
    """What the remember node saves. The last three fields are optional."""

    note: str
    reason: str
    topic: str
    confidence: NotRequired[str]
    source: NotRequired[str]
    project: NotRequired[str]


class MemoriaState(TypedDict, total=False):
    """The state fields the nodes use. Inherit from this in your own graph state."""

    memory_query: str | None
    memories: list[dict[str, Any]]
    memory_to_save: MemoryToSave | None
    saved_memory: dict[str, Any] | None


def make_recall_node(
    client: MemoriaClient,
    *,
    topic: str | None = None,
    limit: int | None = None,
    project: str | None = None,
):
    """Make a node that searches for "memory_query" and fills in "memories".

    With no query it does nothing, so it uses no action.
    """

    async def recall(state: MemoriaState) -> dict[str, Any]:
        query = state.get("memory_query")
        if not query:
            return {"memories": []}
        found = await client.find_memory(query, topic=topic, limit=limit, project=project)
        return {"memories": found}

    return recall


def make_remember_node(client: MemoriaClient):
    """Make a node that saves "memory_to_save" and fills in "saved_memory".

    With nothing to save it does nothing, so it uses no action. After a save it clears
    "memory_to_save", so a graph that loops does not save the same memory twice.
    """

    async def remember(state: MemoriaState) -> dict[str, Any]:
        memory = state.get("memory_to_save")
        if not memory:
            return {"saved_memory": None}
        return {"saved_memory": await client.save_memory(**memory), "memory_to_save": None}

    return remember
