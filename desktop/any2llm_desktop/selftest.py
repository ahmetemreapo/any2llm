"""Check a packaged app from the inside: its document reader, its citation check, and its window."""

import faulthandler
import json
import time
import traceback
from pathlib import Path

from .engine import Engine

TIMEOUT = 60
HANG = 150


def run(report_path: str) -> int:
    report = {}
    # A hang leaves no report, so write where every thread stands and exit.
    stacks = open(f"{report_path}.stacks.txt", "w", encoding="utf-8")  # noqa: SIM115 - needed until exit.
    faulthandler.dump_traceback_later(HANG, exit=True, file=stacks)
    try:
        report["engine"] = _engine()
        report["window"] = _window()
        report["passed"] = True
    except Exception:  # noqa: BLE001 - the report file is the only output a windowed app has.
        report["error"] = traceback.format_exc()
        report["passed"] = False
    faulthandler.cancel_dump_traceback_later()
    Path(report_path).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["passed"] else 1


def _engine() -> dict:
    engine = Engine()
    names = [file["name"] for file in engine.scan([engine.demo()["folder"]])["files"]]
    with engine._task():
        documents, skipped = engine._read(names, None)
    if len(documents) != len(names) or not names:
        raise AssertionError(f"Unread demo files: {skipped}")
    path, document = next((path, document) for path, document in documents.items() if document.pages)
    page = next(page for page in document.pages if len(page.text) > 80)
    quote = " ".join(page.text.split()[:10])
    answer = (f'"{quote}" [{path.name}, p. {page.number}]\n\n'
              f'"This sentence was never written in the document" [{path.name}, p. {page.number}]\n')
    statuses = [item["status"] for item in engine.check(names, answer)["citations"]]
    if statuses != ["verified", "not_found"]:
        raise AssertionError(f"Unexpected citation check: {statuses}")
    return {"files": sorted(path.suffix for path in documents), "check": statuses}


def _window() -> dict:
    from .window import open_window

    result = {}

    def probe(window) -> None:
        deadline = time.monotonic() + TIMEOUT
        while time.monotonic() < deadline and not result.get("tasks"):
            time.sleep(0.5)
            try:
                # The page draws its three tasks only after the engine has answered.
                tasks = window.evaluate_js("document.querySelectorAll('.door').length")
                if tasks:
                    result["tasks"] = tasks
                    result["agent"] = window.evaluate_js("navigator.userAgent")
            except Exception as exc:  # noqa: BLE001 - the page may still be loading.
                result["last_error"] = repr(exc)
        window.destroy()

    open_window(probe)
    if not result.get("tasks"):
        raise AssertionError(f"The page never reached the engine: {result}")
    return result
