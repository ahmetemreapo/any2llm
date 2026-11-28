"""Count extracted content with cl100k_base or an offline estimate."""

import contextlib
import math
import os
import threading
from functools import lru_cache

# The first run downloads the cl100k_base vocabulary (about 1.7 MB) without a timeout.
# On a slow network, estimate instead of waiting; the download keeps going in the
# background and tiktoken caches it for the next run once it completes.
# ANY2LLM_TOKENIZER_TIMEOUT overrides the wait in seconds; 0 skips loading entirely.
LOAD_TIMEOUT = 10.0


def _timeout() -> float:
    try:
        value = float(os.environ["ANY2LLM_TOKENIZER_TIMEOUT"])
    except (KeyError, ValueError):
        return LOAD_TIMEOUT
    return value if math.isfinite(value) and value >= 0 else LOAD_TIMEOUT


def _load():
    import tiktoken

    return tiktoken.get_encoding("cl100k_base")


@lru_cache(maxsize=1)
def get_encoding():
    """Load the vocabulary once, or return None when it is unavailable or too slow to load."""
    timeout = _timeout()
    if timeout == 0:
        return None
    result = {}

    def target():
        with contextlib.suppress(ImportError, OSError, ValueError):
            result["encoding"] = _load()

    loader = threading.Thread(target=target, name="any2llm-tokenizer", daemon=True)
    loader.start()
    loader.join(timeout)
    return result.get("encoding")


def count_tokens(text: str) -> int:
    encoding = get_encoding()
    if encoding is None:
        return (len(text) + 3) // 4
    return len(encoding.encode_ordinary(text))
