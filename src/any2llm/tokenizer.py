"""Count extracted content with cl100k_base or an offline estimate."""

import threading
from functools import lru_cache

# The first run downloads the cl100k_base vocabulary (about 1.7 MB) without a timeout.
# On a slow network, estimate instead of waiting; the download keeps going in the
# background and tiktoken caches it for the next run once it completes.
LOAD_TIMEOUT = 10.0


def _load():
    import tiktoken

    return tiktoken.get_encoding("cl100k_base")


@lru_cache(maxsize=1)
def get_encoding():
    """Load the vocabulary once, or return None when it is unavailable or too slow to load."""
    result = {}

    def target():
        try:
            result["encoding"] = _load()
        except (ImportError, OSError, ValueError):
            pass

    loader = threading.Thread(target=target, name="any2llm-tokenizer", daemon=True)
    loader.start()
    loader.join(LOAD_TIMEOUT)
    return result.get("encoding")


def count_tokens(text: str) -> int:
    encoding = get_encoding()
    if encoding is None:
        return (len(text) + 3) // 4
    return len(encoding.encode_ordinary(text))
