"""Run any2llm's scan, pack, ask, and check steps for the desktop window.

Every result is plain JSON data, so this module can be tested without a window.
"""

import os
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from fnmatch import fnmatchcase
from functools import wraps
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import urlsplit

from any2llm import demo, ocr, tokenizer
from any2llm.ask import _LOCAL_HOSTS, Asker
from any2llm.check import as_json, describe
from any2llm.citations import check_answer, find_citations, resolve_source
from any2llm.config import Settings, load_config, save_config
from any2llm.languages import LANGUAGE_NAMES, system_language
from any2llm.llm import LLMError, connect, detect, list_models, pick_model
from any2llm.messages import MESSAGES, PROMPTS
from any2llm.output import OutputBusy, OutputConflict, write_pack
from any2llm.packer import PRESETS, build_batches
from any2llm.parsers import ParsedFile, metadata_skip
from any2llm.pipeline import parse_paths
from any2llm.prompts import master_prompt
from any2llm.scanner import _SENSITIVE_PATTERNS, scan_folder
from any2llm.secrets import finding_types


class EngineError(Exception):
    """A problem to show in the window: a localized text, and a key for the page's own plainer wording."""

    def __init__(self, text: str, key: str, detail: str = ""):
        super().__init__(text)
        self.key = key
        self.detail = detail


class Cancelled(Exception):
    pass


def _exclusive(method):
    @wraps(method)
    def run(self, *args, **kwargs):
        with self._task():
            return method(self, *args, **kwargs)

    return run


class Engine:
    def __init__(self, emit: Callable[[str, object], None] = lambda kind, data: None):
        self.emit = emit
        try:
            saved = load_config()
        except (OSError, ValueError, RuntimeError):
            saved = None
        self.settings = saved or Settings(lang=system_language())
        self._files: dict[str, tuple[Path, Path]] = {}
        self._output: Path | None = None
        self._parsed: dict[tuple, ParsedFile | str] = {}
        self._lock = threading.Lock()
        self._scanning = threading.Lock()
        self._last = self._running = self._cancelled = 0

    @property
    def msg(self) -> dict[str, str]:
        return MESSAGES[self.settings.lang]

    # Settings

    def info(self) -> dict:
        prompt = PROMPTS[self.settings.lang]
        return {
            "lang": self.settings.lang, "languages": LANGUAGE_NAMES,
            "preset": self.settings.preset, "presets": {key: self.msg[key] for key in PRESETS},
            "auto_open": self.settings.auto_open, "continue": prompt["continue"],
        }

    def save_settings(self, lang: str, preset: str, auto_open: bool) -> dict:
        if lang not in LANGUAGE_NAMES or preset not in PRESETS:
            raise ValueError("Unknown setting")
        self.settings = Settings(lang, preset, bool(auto_open))
        try:
            save_config(self.settings)
        except (OSError, RuntimeError) as exc:
            raise EngineError(f'{self.msg["save_error"]}. {self.msg["save_fix"]}', "save_error") from exc
        return self.info()

    # Documents

    def scan(
        self, sources: list[str], *, recursive: bool = True, exclude: list[str] | None = None,
        include_sensitive: bool = False,
    ) -> dict:
        """List readable files below the given folders and among the given files."""
        # The page may ask again before the first answer arrives.
        with self._scanning:
            self._files = {}
            self._output = None
            skipped = []
            nested = False
            seen = set()
            for source in dict.fromkeys(sources):
                path = Path(os.path.realpath(source))
                if self._output is None:
                    self._output = (path if path.is_dir() else path.parent) / "_llm_pack"
                if path.is_dir():
                    root = path
                    try:
                        result = scan_folder(
                            root, recursive, exclude=exclude or (), include_sensitive=include_sensitive,
                        )
                    except OSError as exc:
                        raise EngineError(f'{self.msg["read_folder"]}: {source}', "read_folder", source) from exc
                    nested = nested or result.has_subfolders
                    candidates = result.candidates
                    skipped += [self._skip(name.as_posix(), reason) for name, reason in result.skipped.items()]
                else:
                    root = path.parent
                    candidates = []
                    if reason := _file_skip(path, include_sensitive=include_sensitive):
                        skipped.append(self._skip(path.name, reason))
                    else:
                        candidates = [Path(path.name)]
                for relative in candidates:
                    if (root / relative) in seen:
                        continue
                    seen.add(root / relative)
                    self._files[self._unique_name(root, relative)] = (root, relative)
            return {
                "files": [{"name": name, "size": _size(root / relative)}
                          for name, (root, relative) in self._files.items()],
                "skipped": skipped, "has_subfolders": nested,
                "output": str(self._output) if self._output else "",
            }

    def _unique_name(self, root: Path, relative: Path) -> str:
        """Tell files with the same name in different sources apart by their folder."""
        name = relative.as_posix()
        if name not in self._files:
            return name
        name = base = f"{root.name}/{name}"
        number = 2
        while name in self._files:
            name = f"{number}/{base}"
            number += 1
        return name

    def _skip(self, name: str, reason: str) -> dict:
        action = "media_help" if reason in {"image", "audio", "video"} else f"{reason}_help"
        return {"name": name, "reason": reason, "text": self.msg[reason], "help": self.msg.get(action, "")}

    def _read(self, names: list[str], ocr_lang: str | None) -> tuple[dict[Path, ParsedFile], list[dict]]:
        if ocr_lang and (error := ocr.setup_error(ocr_lang)):
            raise EngineError(self.msg[error].format(lang=ocr_lang), error, ocr_lang)
        documents: dict[Path, ParsedFile] = {}
        skipped = []
        names = [name for name in names if name in self._files]
        for number, name in enumerate(names, 1):
            self._stop_if_cancelled()
            self.emit("reading", {"name": name, "number": number, "total": len(names)})
            root, relative = self._files[name]
            try:
                stat = (root / relative).stat()
            except OSError:
                skipped.append(self._skip(name, "unreadable"))
                continue
            key = (root / relative, stat.st_size, stat.st_mtime_ns, ocr_lang)
            if key not in self._parsed:
                found, reasons = parse_paths(root, [relative], ocr_lang=ocr_lang)
                self._parsed[key] = found.get(relative) or reasons[relative]
            parsed = self._parsed[key]
            if isinstance(parsed, str):
                skipped.append(self._skip(name, parsed))
            else:
                documents[Path(name)] = parsed
        self._stop_if_cancelled()
        return documents, skipped

    def _require(self, documents: dict, skipped: list[dict]) -> None:
        if not documents:
            reasons = "\n".join(f'{item["name"]}: {item["text"]}' for item in skipped[:5])
            raise EngineError(f'{self.msg["empty"]}\n{reasons}', "empty", reasons)

    def cancel(self) -> None:
        """Stop every task started so far."""
        self._cancelled = self._last

    @contextmanager
    def _task(self) -> Iterator[None]:
        """Run one task at a time. A new task waits until a cancelled one has stopped."""
        self._last = number = self._last + 1
        with self._lock:
            self._running = number
            self._stop_if_cancelled()
            yield

    def _stop_if_cancelled(self) -> None:
        if self._running <= self._cancelled:
            raise Cancelled

    # Tasks

    @_exclusive
    def pack(
        self, names: list[str], *, task: str = "", preset: str | None = None, max_tokens: int | None = None,
        output: str = "", ocr_lang: str | None = None,
    ) -> dict:
        documents, skipped = self._read(names, ocr_lang)
        self._require(documents, skipped)
        preset = preset or self.settings.preset
        self.emit("packing", None)
        try:
            batches = build_batches(documents, preset=preset, max_tokens=max_tokens)
        except ValueError as exc:
            raise EngineError(self.msg["limit_error"], "limit_error") from exc
        self._stop_if_cancelled()
        has_ocr = any(page.ocr for document in documents.values() for page in document.pages)
        prompt = master_prompt(list(batches), self.settings.lang, task, has_ocr=has_ocr)
        folder = Path(output) if output else self._output
        try:
            write_pack(folder, {**batches, "PROMPT.txt": prompt})
        except OSError as exc:
            key = "busy" if isinstance(exc, OutputBusy) else (
                "collision" if isinstance(exc, OutputConflict) else "write_error")
            raise EngineError(f"{self.msg[key]}: {exc.filename or folder}", key, str(folder)) from exc
        limited = max_tokens is not None or PRESETS[preset] is not None
        tokens = "tokens_unlimited" if not limited else (
            "tokens_estimated" if tokenizer.get_encoding() is None else "tokens_cl100k")
        return {
            "folder": str(folder), "prompt": prompt, "documents": len(documents), "skipped": skipped,
            "batches": [{"name": name, "size": len(text.encode("utf-8"))} for name, text in batches.items()],
            "tokens": self.msg[tokens], "next": self.msg["next"] if len(batches) > 1 else "",
            "notes": self._notes(documents),
        }

    def _notes(self, documents: dict[Path, ParsedFile]) -> list[dict]:
        """Page problems, OCR pages, and possible credentials the user should look at."""
        notes = []
        for path, document in documents.items():
            for kind, pages in (
                ("no_page_text", [page.number for page in document.pages if page.no_text]),
                ("partial", [page.number for page in document.pages if page.partial and not page.no_text]),
                ("ocr_pages", [page.number for page in document.pages if page.ocr]),
            ):
                if pages:
                    notes.append({"kind": kind, "file": path.as_posix(), "pages": pages})
            notes += [{"kind": "sensitive", "file": path.as_posix(), "text": self.msg[finding]}
                      for finding in finding_types(document.text)]
        return notes

    @_exclusive
    def check(self, names: list[str], answer: str, *, ocr_lang: str | None = None) -> dict:
        if len(names) > 50:
            # In large sets, read only the files the answer cites.
            cited = {resolve_source(citation.source, names) for citation in find_citations(answer)}
            names = [name for name in names if name in cited]
        documents, skipped = self._read(names, ocr_lang)
        return {**self._report(answer, documents), "skipped": skipped}

    def _report(self, answer: str, documents: dict[Path, ParsedFile]) -> dict:
        report = check_answer(answer, {path.as_posix(): parsed for path, parsed in documents.items()})
        data = as_json(report)
        for item, check in zip(data["citations"], report.checks, strict=True):
            item["text"] = describe(check, self.msg)
        return data

    def models(self, api: str = "") -> dict:
        """Find the local model server and its models."""
        key = os.environ.get("ANY2LLM_API_KEY", "")
        try:
            kind, base = detect(api or os.environ.get("ANY2LLM_API") or None, key)
        except LLMError as exc:
            text = self.msg[exc.key].format(address=exc.detail, model="", detail="")
            raise EngineError(text, exc.key, exc.detail) from exc
        names = list_models(kind, base, key)
        host = urlsplit(base).hostname or ""
        return {
            "api": base, "models": names, "model": pick_model(names),
            "warning": "" if host in _LOCAL_HOSTS else self.msg["llm_remote"].format(host=host),
        }

    @_exclusive
    def ask(
        self, names: list[str], question: str, *, api: str = "", model: str = "", context: int | None = None,
        check: bool = True, ocr_lang: str | None = None,
    ) -> dict:
        """Stream an answer from a local model as "text" events, then check its citations."""
        base = api
        try:
            backend = connect(api or None, model or None, context)
            base = backend.base
            documents, skipped = self._read(names, ocr_lang)
            self._require(documents, skipped)

            def on_text(text: str) -> None:
                self._stop_if_cancelled()
                self.emit("text", text)

            def on_status(text: str) -> None:
                self._stop_if_cancelled()
                self.emit("status", text)

            answer = Asker(backend, documents, self.settings.lang, status=on_status).answer(question, on_text)
        except LLMError as exc:
            text = self.msg[exc.key].format(address=exc.detail or base, model=exc.detail or model, detail=exc.detail)
            raise EngineError(text, exc.key, exc.detail or base) from exc
        self._stop_if_cancelled()
        report = self._report(answer, documents) if answer and check else None
        return {"answer": answer, "model": backend.label, "report": report, "skipped": skipped}

    def demo(self) -> dict:
        """Copy the bundled example documents to a new temporary folder."""
        lang = "tr" if self.settings.lang == "tr" else "en"
        try:
            folder = Path(mkdtemp(prefix="any2llm-demo-"))
            demo.copy_sources(lang, folder)
        except OSError as exc:
            raise EngineError(self.msg["demo_error"], "demo_error") from exc
        return {"folder": str(folder), "question": demo.QUESTIONS[lang]}


def _file_skip(path: Path, *, include_sensitive: bool) -> str | None:
    """Apply the scanner's rules to one file the user picked directly."""
    if not include_sensitive and any(fnmatchcase(path.name.lower(), pattern) for pattern in _SENSITIVE_PATTERNS):
        return "sensitive"
    try:
        return metadata_skip(path) if path.is_file() else "unreadable"
    except OSError:
        return "unreadable"


def _size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0
