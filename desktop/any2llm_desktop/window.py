"""Open the window and connect the page to the engine."""

import json
import sys
from pathlib import Path

import webview
from webview.dom import DOMEventHandler

from any2llm.cli import _open_folder
from any2llm.clipboard import copy_prompt

from .engine import Cancelled, Engine, EngineError

UI = Path(__file__).parent / "ui" / "index.html"


class Bridge:
    """The methods the page can call. Each returns {"ok": …}, {"error": …, "key": …}, or {"cancelled": true}."""

    def __init__(self):
        self._window = None
        self._engine = Engine(self._emit)

    def _emit(self, kind: str, data: object) -> None:
        if self._window is not None:
            self._window.run_js(f"window.onEngine({json.dumps(kind)}, {json.dumps(data)})")

    def call(self, name: str, *args, **kwargs) -> dict:
        try:
            return {"ok": getattr(self._engine, name)(*args, **kwargs)}
        except Cancelled:
            return {"cancelled": True}
        except EngineError as exc:
            return {"error": str(exc), "key": exc.key, "detail": exc.detail}

    def info(self):
        return self.call("info")

    def save_settings(self, lang, preset, auto_open):
        return self.call("save_settings", lang, preset, auto_open)

    def scan(self, sources, options):
        return self.call("scan", sources, **options)

    def pack(self, names, options):
        return self.call("pack", names, **options)

    def check(self, names, answer, options):
        return self.call("check", names, answer, **options)

    def models(self, api=""):
        return self.call("models", api)

    def ask(self, names, question, options):
        return self.call("ask", names, question, **options)

    def demo(self):
        return self.call("demo")

    def cancel(self):
        return self.call("cancel")

    def choose_files(self):
        return list(self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True) or ())

    def choose_folder(self):
        return list(self._window.create_file_dialog(webview.FileDialog.FOLDER) or ())

    def open_folder(self, folder):
        _open_folder(Path(folder))

    def copy(self, text):
        return copy_prompt(text)

    def mcp_config(self, folder):
        """The entry that connects this app to Claude, Cursor, and other MCP clients."""
        server = {"command": sys.executable, "args": ["mcp", folder]}
        return json.dumps({"mcpServers": {"any2llm": server}}, ensure_ascii=False, indent=2)


def open_window(on_ready=None) -> None:
    bridge = Bridge()
    window = webview.create_window(
        "any2llm", str(UI), js_api=bridge, width=1120, height=760, min_size=(720, 520), text_select=True,
    )
    bridge._window = window

    def dropped(event: dict) -> None:
        paths = [file.get("pywebviewFullPath") for file in event["dataTransfer"]["files"]]
        bridge._emit("dropped", [path for path in paths if path])

    def loaded() -> None:
        events = window.dom.document.events
        events.dragover += DOMEventHandler(lambda _: None, prevent_default=True, debounce=500)
        events.drop += DOMEventHandler(dropped, prevent_default=True)

    window.events.loaded += loaded
    webview.start(on_ready, window if on_ready else None, gui="qt" if sys.platform.startswith("linux") else None)
