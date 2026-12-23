import asyncio
import socket
import ssl

import httpx2
import pytest
from fake_memoria import BROKEN_KEY, BUSY_KEY, EMPTY_KEY, GOOD_KEY
from langgraph.graph import END, START, StateGraph

from memoria_langgraph import (
    MemoriaClient,
    MemoriaServerError,
    MemoriaState,
    NoActionsError,
    RateLimitError,
    RefusedKeyError,
    RequestRefusedError,
    make_recall_node,
    make_remember_node,
)
from memoria_langgraph.client import _reason

MEMORY = {"note": "Water the plants.", "reason": "They were dry.", "topic": "home/plants"}


def run_graph(name, node, state):
    graph = (
        StateGraph(MemoriaState)
        .add_node(name, node)
        .add_edge(START, name)
        .add_edge(name, END)
        .compile()
    )
    return asyncio.run(graph.ainvoke(state))


def test_remember_then_recall(fake):
    client = MemoriaClient()
    saved = run_graph("remember", make_remember_node(client), {"memory_to_save": MEMORY})
    assert saved["saved_memory"]["memory_id"] == "mem-00000001"
    assert saved["memory_to_save"] is None

    node = make_recall_node(client, topic="home", limit=3)
    found = run_graph("recall", node, {"memory_query": "plants?"})
    assert [memory["note"] for memory in found["memories"]] == [MEMORY["note"]]
    assert fake.calls == [
        ("save_memory", MEMORY),
        ("find_memory", {"query": "plants?", "topic": "home", "limit": 3}),
    ]


def test_recall_with_no_match(fake):
    found = run_graph("recall", make_recall_node(MemoriaClient()), {"memory_query": "plants?"})
    assert found["memories"] == []


def test_nodes_with_nothing_to_do_use_no_actions(fake):
    client = MemoriaClient()
    assert asyncio.run(make_recall_node(client)({})) == {"memories": []}
    assert asyncio.run(make_remember_node(client)({})) == {"saved_memory": None}
    assert fake.calls == []


@pytest.mark.parametrize(
    ("key", "error", "message"),
    [
        ("mem_fake_wrong", RefusedKeyError, "refused the API key"),
        (EMPTY_KEY, NoActionsError, "out of Memoria actions"),
        (BUSY_KEY, RateLimitError, "7 seconds"),
        (BROKEN_KEY, MemoriaServerError, "HTTP 503"),
    ],
)
def test_clear_errors(fake, key, error, message):
    with pytest.raises(error, match=message) as caught:
        asyncio.run(MemoriaClient(api_key=key).find_memory("plants?"))
    assert key not in str(caught.value)


def test_slow_answer(fake):
    fake.delay = 2
    assert asyncio.run(MemoriaClient().find_memory("plants?")) == []

    with pytest.raises(MemoriaServerError, match="timeout while waiting for an answer"):
        asyncio.run(MemoriaClient(answer_timeout=1).find_memory("plants?"))
    assert len(fake.calls) == 2  # one per search: the timeout was not retried


def test_connection_error_shows_the_reason_but_not_the_key():
    client = MemoriaClient()
    with pytest.raises(MemoriaServerError, match=r"Reason: connection failed \(.+\)") as caught:
        asyncio.run(client.save_memory(**MEMORY))
    assert "nothing was saved" in str(caught.value)
    assert GOOD_KEY not in str(caught.value)


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (socket.gaierror(11001, "getaddrinfo failed"), "DNS lookup failed"),
        (ssl.SSLError(1, "certificate verify failed"), "TLS failed"),
        (httpx2.ConnectTimeout("slow"), "timeout while connecting"),
        (httpx2.LocalProtocolError("Bearer mem_secret"), "network error (LocalProtocolError)"),
    ],
)
def test_reason_is_found_inside_grouped_errors(error, reason):
    wrapped = httpx2.ConnectError("failed")
    wrapped.__cause__ = error
    group = ExceptionGroup("tasks", [error if isinstance(error, httpx2.TransportError) else wrapped])
    assert _reason(group).startswith(reason)
    assert "mem_secret" not in _reason(group)


def test_unknown_memory_id(fake):
    with pytest.raises(RequestRefusedError, match="^No memory with ID 'mem-nope'"):
        asyncio.run(MemoriaClient().get_receipt("mem-nope"))
