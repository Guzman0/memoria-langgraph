"""Run demo.py the way a person does: every command is its own process."""

import json
import subprocess
import sys
from pathlib import Path

from fake_memoria import GOOD_KEY

DEMO = Path(__file__).parent.parent / "demo.py"
NOTE = "Check who controls the upgrade key before using a protocol."


def demo(folder, *arguments):
    result = subprocess.run(
        [sys.executable, str(DEMO), *arguments],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert GOOD_KEY not in result.stdout + result.stderr
    return result


def test_recall_works_in_a_new_process(fake, tmp_path):
    before = demo(tmp_path, "recall")
    assert before.returncode == 0, before.stderr
    assert "Found: 0" in before.stdout

    saved = demo(tmp_path, "save")
    assert saved.returncode == 0, saved.stderr
    assert "Saved: mem-00000001" in saved.stdout

    # The process that saved has ended. This new one can only know the note from Memoria.
    recalled = demo(tmp_path, "recall")
    assert recalled.returncode == 0, recalled.stderr
    assert "Found: 1" in recalled.stdout
    assert NOTE in recalled.stdout
    assert [name for name, _ in fake.calls] == ["find_memory", "save_memory", "find_memory"]


def test_shared_finds_a_memory_saved_by_another_tool(fake, tmp_path):
    fake.memories.append(
        {
            "memory_id": "mem-0000000a",
            "note": "Verify the contract source.",
            "reason": "Fake tokens copy real names.",
            "topic": "research/safety",
            "verification": "verified",
        }
    )
    result = demo(tmp_path, "shared")
    assert result.returncode == 0, result.stderr
    for text in ("mem-0000000a (verified)", "Verify the contract source.", "Fake tokens"):
        assert text in result.stdout

    result = demo(tmp_path, "shared", "--question", "Who is Acme?", "--topic", "customers")
    assert "Found: 0" in result.stdout
    assert [(call["query"], call["topic"]) for _, call in fake.calls] == [
        ("What do we check before sharing a token link?", "research/safety"),
        ("Who is Acme?", "customers"),
    ]


def test_receipt_is_exact_utf8_without_bom(fake, tmp_path):
    fake.memories.append({"memory_id": "mem-00000001"})
    result = demo(tmp_path, "receipt", "mem-00000001")
    assert result.returncode == 0, result.stderr
    raw = (tmp_path / "receipt.json").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert "caf\u00e9 \u2713".encode() in raw
    assert json.loads(raw) == {**fake.receipt, "memory_id": "mem-00000001"}


def test_missing_key_is_one_clear_line(monkeypatch, tmp_path):
    monkeypatch.delenv("MEMORIA_API_KEY")
    result = demo(tmp_path, "save")
    assert result.returncode == 1
    assert result.stderr.startswith("Error: No Memoria API key found.")
    assert "Traceback" not in result.stderr
