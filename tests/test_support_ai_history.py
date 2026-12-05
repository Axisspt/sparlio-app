"""Unit tests for Sparlio AI Hilfsdienst multi-turn history normalization."""
from services.gemini_chat import normalize_history


def test_normalize_history_merges_same_role_and_caps():
    hist = [
        {"role": "assistant", "content": "Hi"},
        {"role": "user", "content": "Liste?"},
        {"role": "user", "content": "Und Märkte?"},
        {"role": "assistant", "content": "Klar."},
        {"role": "user", "content": "KI-Berater?"},
    ]
    out = normalize_history(hist, limit=12)
    assert out[0]["role"] == "user"
    assert "Liste?" in out[0]["content"]
    assert "Märkte?" in out[0]["content"]
    assert out[1]["role"] == "assistant"
    assert out[2]["role"] == "user"
    assert out[2]["content"] == "KI-Berater?"


def test_normalize_history_default_cap_is_twelve():
    hist = []
    for i in range(20):
        hist.append({"role": "user", "content": f"u{i}"})
        hist.append({"role": "assistant", "content": f"a{i}"})
    out = normalize_history(hist)
    assert len(out) <= 12
    assert out[0]["role"] == "user"


def test_normalize_history_limit_keeps_tail_starting_with_user():
    hist = []
    for i in range(20):
        hist.append({"role": "user", "content": f"u{i}"})
        hist.append({"role": "assistant", "content": f"a{i}"})
    out = normalize_history(hist, limit=4)
    assert len(out) == 4
    assert out[0]["role"] == "user"
    assert out[-1]["role"] == "assistant"
