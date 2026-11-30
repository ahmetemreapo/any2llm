"""Ask a local model the hard-document questions and check every citation in its answers.

Run python examples/eval_hard_docs.py [MODEL] from the repository root with Ollama (or another local server) running.
The first run downloads the three public PDFs into examples/hard-docs/pdfs/ and checks their SHA-256, so every run
uses the same files. See examples/hard-docs/README.md for the documents, the questions, and earlier results.
"""

import hashlib
import sys
import time
import urllib.request
from pathlib import Path

from any2llm.ask import Asker
from any2llm.citations import FAILED, NO_QUOTE, PASSED
from any2llm.llm import connect
from any2llm.sources import load

HERE = Path(__file__).resolve().parent / "hard-docs"
PDFS = HERE / "pdfs"
DOCUMENTS = {
    "fed-mpr-2025-06.pdf": (
        "https://www.federalreserve.gov/monetarypolicy/files/20250620_mprfullreport.pdf",
        "6f8538cb4ce2902ac35cc9ec8311feda6c5c94953b76db50de94192741bb07f4",
    ),
    "nist-ai-rmf.pdf": (
        "https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf",
        "7576edb531d9848825814ee88e28b1795d3a84b435b4b797d3670eafdc4a89f1",
    ),
    "bert-naacl2019.pdf": (
        "https://aclanthology.org/N19-1423.pdf",
        "987545ffb087f1ece898142c403a516baeabeb70ce19089397fac6f7db12c3d4",
    ),
}


def download() -> None:
    PDFS.mkdir(exist_ok=True)
    for name, (url, sha256) in DOCUMENTS.items():
        path = PDFS / name
        if not path.exists():
            print(f"Downloading {name}…")
            request = urllib.request.Request(url, headers={"User-Agent": "any2llm-eval"})
            with urllib.request.urlopen(request, timeout=120) as response:
                path.write_bytes(response.read())
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
            raise SystemExit(f"{path} is not the expected file. Delete it and run again.")


def questions(name: str) -> list[str]:
    text = (HERE / "questions" / f"{Path(name).stem}.md").read_text(encoding="utf-8")
    return [line.split(". ", 1)[1] for line in text.splitlines() if ". " in line]


def main() -> None:
    download()
    backend = connect(model=sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"{backend.model}, context {backend.context}")
    answered = verified = 0
    for name in DOCUMENTS:
        library = load(PDFS, recursive=False, keep=lambda paths, name=name: [p for p in paths if p == name])
        for number, question in enumerate(questions(name), 1):
            start = time.monotonic()
            asker = Asker(backend, library.documents, "en")
            answer = asker.answer(question, lambda _: None)
            report = asker.check(answer)
            passed, failed, unquoted = report.count(*PASSED), report.count(*FAILED), report.count(NO_QUOTE)
            answered += 1
            verified += passed > 0 and not failed and not unquoted
            print(f"{Path(name).stem} q{number}: {passed} verified, {failed} failed, {unquoted} without quote, "
                  f"{time.monotonic() - start:.0f} s")
            for check in report.checks:
                if check.status in FAILED or check.status == NO_QUOTE:
                    where = f", found on p. {check.found_page}" if check.found_page else ""
                    print(f"    {check.status}: [{check.citation.label}]{where} {check.citation.quote or ''}")
    print(f"{verified} of {answered} answers fully verified")


if __name__ == "__main__":
    main()
