import pytest
from fake_memoria import GOOD_KEY, FakeMemoria


@pytest.fixture(autouse=True)
def never_use_the_real_memoria(monkeypatch, tmp_path):
    """Every test gets an empty home folder, a fake key and a dead address."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("MEMORIA_API_KEY", GOOD_KEY)
    monkeypatch.setenv("MEMORIA_URL", "http://127.0.0.1:9")


@pytest.fixture
def fake(monkeypatch, never_use_the_real_memoria):
    server = FakeMemoria()
    server.start()
    monkeypatch.setenv("MEMORIA_URL", server.url)
    yield server
    server.stop()
