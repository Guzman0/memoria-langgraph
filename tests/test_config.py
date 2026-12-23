import json

import pytest

from memoria_langgraph import MemoriaError, MissingKeyError
from memoria_langgraph.config import load_api_key, load_endpoint


def write_config(home, text, encoding="utf-8"):
    folder = home / ".memoria"
    folder.mkdir()
    (folder / "config.json").write_text(text, encoding=encoding)


def test_environment_key_wins(monkeypatch, tmp_path):
    write_config(tmp_path, '{"apiKey": "mem_file"}')
    monkeypatch.setenv("MEMORIA_API_KEY", " mem_env ")
    assert load_api_key() == "mem_env"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_key_from_config_file(monkeypatch, tmp_path, encoding):
    monkeypatch.delenv("MEMORIA_API_KEY")
    write_config(tmp_path, json.dumps({"apiKey": "mem_file"}), encoding)
    assert load_api_key() == "mem_file"


def test_missing_key(monkeypatch):
    monkeypatch.delenv("MEMORIA_API_KEY")
    with pytest.raises(MissingKeyError, match="Set MEMORIA_API_KEY"):
        load_api_key()


def test_broken_config_never_shows_the_key(monkeypatch, tmp_path):
    monkeypatch.delenv("MEMORIA_API_KEY")
    write_config(tmp_path, '{"apiKey": "mem_secret"')
    with pytest.raises(MissingKeyError) as caught:
        load_api_key()
    assert "mem_secret" not in str(caught.value)
    assert caught.value.__suppress_context__


def test_endpoint(monkeypatch):
    monkeypatch.delenv("MEMORIA_URL")
    assert load_endpoint() == "https://www.memoriaagent.site/mcp"
    assert load_endpoint("http://localhost:8000/mcp") == "http://localhost:8000/mcp"
    with pytest.raises(MemoriaError, match="https"):
        load_endpoint("http://example.com")
