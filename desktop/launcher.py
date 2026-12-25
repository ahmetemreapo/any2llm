"""Entry point of the packaged app.

One program has three jobs: the window, the any2llm command line (which includes the MCP server),
and the helper processes that any2llm starts as ``sys.executable … -m any2llm.<module>``.
"""

import os
import runpy
import subprocess
import sys

HELPERS = {"any2llm.parse_worker", "any2llm.clipboard"}


def _restore_library_path() -> None:
    # PyInstaller points LD_LIBRARY_PATH at its own files. System programs such as
    # xdg-open, pdftotext, and tesseract must load the system's libraries instead.
    original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is not None:
        os.environ["LD_LIBRARY_PATH"] = original
    else:
        os.environ.pop("LD_LIBRARY_PATH", None)


def _hide_consoles() -> None:
    # Without this flag, each helper program opens a console window for a moment.
    start = subprocess.Popen.__init__

    def quiet(self, *args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        start(self, *args, **kwargs)

    subprocess.Popen.__init__ = quiet


def _leave(code: int) -> None:
    # Closing the window ends the app, even while a document or an answer is still in progress.
    # A normal exit would wait for that work, and some web engines hang while Python shuts down.
    for stream in (sys.stdout, sys.stderr):
        if stream is not None:
            stream.flush()
    os._exit(code)


def main() -> int:
    if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
        _restore_library_path()
    if sys.platform == "win32":
        _hide_consoles()
    argv = sys.argv[1:]
    if "-m" in argv[:3]:
        position = argv.index("-m") + 1
        module = argv[position]
        if module not in HELPERS:
            return 2
        sys.argv = argv[position:]
        runpy.run_module(module, run_name="__main__", alter_sys=True)
        return 0
    if argv[:1] == ["--self-test"]:
        from any2llm_desktop.selftest import run

        _leave(run(argv[1]))
    if argv:
        # A windowed Windows app has no console streams unless they are redirected.
        for name in ("stdout", "stderr"):
            if getattr(sys, name) is None:
                setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))  # noqa: SIM115 - open until exit.
        from any2llm.cli import main as cli

        return cli()
    from any2llm_desktop.window import open_window

    open_window()
    _leave(0)


if __name__ == "__main__":
    sys.exit(main())
