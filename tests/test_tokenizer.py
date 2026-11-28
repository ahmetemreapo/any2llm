from unittest.mock import Mock

import tiktoken

from any2llm.tokenizer import count_tokens, get_encoding


def test_uses_cl100k_and_encodes_special_markers_as_text(monkeypatch):
    encoding = Mock()
    encoding.encode_ordinary.return_value = [1, 2]
    load = Mock(return_value=encoding)
    monkeypatch.setattr(tiktoken, "get_encoding", load)
    get_encoding.cache_clear()
    try:
        assert count_tokens("<|endoftext|>") == 2
        assert get_encoding() is encoding
        load.assert_called_once_with("cl100k_base")
        encoding.encode_ordinary.assert_called_once_with("<|endoftext|>")
    finally:
        get_encoding.cache_clear()


def test_offline_estimate(monkeypatch):
    load = Mock(side_effect=OSError("offline"))
    monkeypatch.setattr(tiktoken, "get_encoding", load)
    get_encoding.cache_clear()
    try:
        assert [count_tokens(s) for s in ("", "a", "1234", "12345")] == [0, 1, 1, 2]
        load.assert_called_once_with("cl100k_base")
    finally:
        get_encoding.cache_clear()


def test_slow_download_falls_back_to_estimate(monkeypatch):
    import threading

    from any2llm import tokenizer

    release = threading.Event()

    def slow(name):
        release.wait(5)
        raise OSError("slow network")

    monkeypatch.setattr(tiktoken, "get_encoding", slow)
    monkeypatch.setattr(tokenizer, "LOAD_TIMEOUT", 0.05)
    get_encoding.cache_clear()
    try:
        assert get_encoding() is None
        assert count_tokens("12345") == 2
    finally:
        release.set()
        get_encoding.cache_clear()


def test_zero_timeout_skips_loading(monkeypatch):
    load = Mock()
    monkeypatch.setattr(tiktoken, "get_encoding", load)
    monkeypatch.setenv("ANY2LLM_TOKENIZER_TIMEOUT", "0")
    get_encoding.cache_clear()
    try:
        assert get_encoding() is None
        assert count_tokens("12345") == 2
        load.assert_not_called()
    finally:
        get_encoding.cache_clear()


def test_invalid_timeout_uses_default(monkeypatch):
    from any2llm import tokenizer

    for value in ("", "abc", "-1", "nan", "inf"):
        monkeypatch.setenv("ANY2LLM_TOKENIZER_TIMEOUT", value)
        assert tokenizer._timeout() == tokenizer.LOAD_TIMEOUT
    monkeypatch.setenv("ANY2LLM_TOKENIZER_TIMEOUT", "2.5")
    assert tokenizer._timeout() == 2.5
