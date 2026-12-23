"""Test agent.py with a scripted stand-in for the model. It shows the wiring, not a real reply."""

import asyncio
import json
import os
import sys

import pytest

import agent
from memoria_langgraph import MemoriaClient

RULE = {
    "memory_id": "mem-0000000a",
    "note": "Verify the contract source.",
    "reason": "Fake tokens copy real names.",
    "topic": "research/safety",
    "verification": "verified",
}


def run(model):
    asyncio.run(agent.compare(MemoriaClient(), model, "What do we check?", "research/safety"))


def scripted(prompts):
    def model(prompt):
        prompts.append(prompt)
        return "HOLD: check it first" if RULE["note"] in prompt else "POST: It is live!"

    return model


def test_only_the_rule_differs_and_it_changes_the_outcome(fake, capsys):
    fake.memories.append(RULE)
    prompts = []
    run(scripted(prompts))

    without, with_memoria = capsys.readouterr().out.split("With Memoria")
    assert "the link would go out" in without and "mem-0000000a" not in without
    assert "the link is held back" in with_memoria
    assert "mem-0000000a (verified)" in with_memoria
    rule = "- Verify the contract source. (Fake tokens copy real names.)"
    assert prompts[1] == prompts[0].replace("None.", rule)
    assert [name for name, _ in fake.calls] == ["find_memory"]


def test_an_unverified_memory_does_not_become_a_rule(fake, capsys):
    fake.memories.append({**RULE, "verification": "failed"})
    prompts = []
    run(scripted(prompts))
    assert prompts[0] == prompts[1]


def test_an_unclear_reply_is_an_error(fake):
    with pytest.raises(agent.ModelError, match="neither POST nor HOLD"):
        run(lambda prompt: "Sure!")


def test_claude_code_gets_no_tools_servers_key_or_project_files(monkeypatch, tmp_path):
    """A stand-in "claude" reports how it was started."""
    script = tmp_path / "stand_in.py"
    script.write_text(
        "import json, os, sys\n"
        "print(json.dumps({'args': sys.argv[1:], 'files': os.listdir(), 'env': list(os.environ),"
        " 'prompt': sys.stdin.buffer.read().decode('utf-8')}))\n",
        encoding="utf-8",
    )
    if os.name == "nt":
        # npm installs Claude Code as a .cmd file, so this checks the quoting too.
        program = tmp_path / "claude.cmd"
        program.write_text(f'@"{sys.executable}" "{script}" %*\r\n')
    else:
        program = tmp_path / "claude"
        program.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
        program.chmod(0o755)
    monkeypatch.setattr(agent.shutil, "which", lambda name: str(program))

    started = json.loads(agent.ask_claude_code("caf\u00e9 \u2713\nline two"))
    assert started["args"] == [
        "-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--tools", "",
    ]  # fmt: skip
    assert started["files"] == []
    assert not [name for name in started["env"] if name.startswith("MEMORIA_")]
    assert started["prompt"].splitlines() == ["caf\u00e9 \u2713", "line two"]


def test_missing_claude_code_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(agent.shutil, "which", lambda name: None)
    with pytest.raises(agent.ModelError, match="Claude Code was not found"):
        agent.ask_claude_code("hello")
