import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

DESKTOP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESKTOP))

from any2llm_desktop import engine as engine_module  # noqa: E402
from any2llm_desktop.engine import Cancelled, Engine, EngineError  # noqa: E402


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr("any2llm.config.config_path", lambda: tmp_path / "config" / "config.json")
    monkeypatch.setenv("ANY2LLM_TOKENIZER_TIMEOUT", "0")
    events = []
    result = Engine(lambda kind, data: events.append((kind, data)))
    result.events = events
    result.save_settings("en", "Balanced", False)
    return result


def _folder(tmp_path, name, **files):
    folder = tmp_path / name
    folder.mkdir()
    for file, text in files.items():
        (folder / f"{file}.txt").write_text(text, encoding="utf-8")
    return folder


def test_pack_writes_batches_and_prompt(engine, tmp_path):
    folder = _folder(tmp_path, "docs", a="The rent is 400 euros.", b="Second file.")
    found = engine.scan([str(folder)])
    result = engine.pack([file["name"] for file in found["files"]], task="Find the rent")
    output = Path(result["folder"])
    assert output == folder / "_llm_pack"
    assert "The rent is 400 euros." in (output / result["batches"][0]["name"]).read_text(encoding="utf-8")
    assert "Find the rent" in (output / "PROMPT.txt").read_text(encoding="utf-8")
    assert result["documents"] == 2
    json.dumps(result)


def test_same_names_from_two_folders_stay_apart(engine, tmp_path):
    one = _folder(tmp_path, "one", note="The first note says seven apples.")
    two = _folder(tmp_path, "two", note="The second note says nine pears.")
    found = engine.scan([str(one / "note.txt"), str(two / "note.txt"), str(one)])
    names = [file["name"] for file in found["files"]]
    assert names == ["note.txt", "two/note.txt"]
    report = engine.check(names, '"The second note says nine pears" [two/note.txt]')
    assert [item["status"] for item in report["citations"]] == ["verified"]


def test_check_describes_each_citation(engine, tmp_path):
    folder = _folder(tmp_path, "docs", lease="The tenant pays 1,240 euros each month.")
    names = [file["name"] for file in engine.scan([str(folder)])["files"]]
    report = engine.check(names, '"The tenant pays 1,240 euros" [lease.txt]\n\n"pays 999 euros a week" [lease.txt]')
    assert [item["status"] for item in report["citations"]] == ["verified", "not_found"]
    assert all(item["text"] for item in report["citations"])


def test_picked_sensitive_file_needs_consent(engine, tmp_path):
    path = tmp_path / "credentials.txt"
    path.write_text("name and password", encoding="utf-8")
    found = engine.scan([str(path)])
    assert not found["files"] and found["skipped"][0]["reason"] == "sensitive"
    assert engine.scan([str(path)], include_sensitive=True)["files"]


def test_unreadable_selection_is_an_error_with_the_reason(engine, tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.4 broken")
    names = [file["name"] for file in engine.scan([str(path)])["files"]]
    with pytest.raises(EngineError, match="broken.pdf"):
        engine.pack(names)


def test_pack_keeps_a_file_it_does_not_own(engine, tmp_path):
    folder = _folder(tmp_path, "docs", a="Some text here.")
    (folder / "_llm_pack").mkdir()
    (folder / "_llm_pack" / "PROMPT.txt").write_text("mine", encoding="utf-8")
    names = [file["name"] for file in engine.scan([str(folder)])["files"]]
    with pytest.raises(EngineError):
        engine.pack(names)
    assert (folder / "_llm_pack" / "PROMPT.txt").read_text(encoding="utf-8") == "mine"


def test_ask_streams_checks_and_can_be_cancelled(engine, tmp_path, monkeypatch):
    folder = _folder(tmp_path, "docs", lease="The tenant pays 1,240 euros each month.")
    names = [file["name"] for file in engine.scan([str(folder)])["files"]]
    answer = '"The tenant pays 1,240 euros" [lease.txt]'

    class Backend:
        base, model, context, label = "http://localhost:1", "fake", 8192, "fake"

    class FakeAsker(engine_module.Asker):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs, send=lambda *a, on_text=None, **k: (on_text(answer), answer)[1])

    monkeypatch.setattr(engine_module, "connect", lambda *args: Backend())
    monkeypatch.setattr(engine_module, "Asker", FakeAsker)
    result = engine.ask(names, "What is the rent?")
    assert result["answer"] == answer and result["report"]["passed"]
    assert ("text", answer) in engine.events

    engine.emit = lambda kind, data: engine.cancel()
    with pytest.raises(Cancelled):
        engine.ask(names, "What is the rent?")


def test_launcher_runs_the_reader_and_the_command_line(tmp_path):
    path = tmp_path / "note.txt"
    path.write_text("Plain words.", encoding="utf-8")
    launcher = str(DESKTOP / "launcher.py")
    reader = subprocess.run(
        [sys.executable, launcher, "-E", "-P", "-m", "any2llm.parse_worker", str(path.resolve()), ""],
        capture_output=True, check=True,
    )
    assert json.loads(reader.stdout)["text"].strip() == "Plain words."
    refused = subprocess.run([sys.executable, launcher, "-m", "http.server"], capture_output=True)
    assert refused.returncode == 2
    version = subprocess.run([sys.executable, launcher, "--version"], capture_output=True, text=True, check=True)
    assert version.stdout.startswith("any2llm")


def test_a_cancelled_task_stays_stopped_when_the_next_one_starts(engine, tmp_path):
    folder = _folder(tmp_path, "docs", a="First text.", b="Second text.")
    names = [file["name"] for file in engine.scan([str(folder)])["files"]]
    outcome = {}
    second = threading.Thread(target=lambda: outcome.update(second=engine.check(names, "none")))

    def emit(kind, data):
        if threading.current_thread() is not second and not second.ident:
            engine.cancel()
            second.start()

    engine.emit = emit
    with pytest.raises(Cancelled):
        engine.check(names, "none")
    second.join(20)
    assert outcome["second"]["total"] == 0


def test_two_scans_at_once_do_not_mix(engine, tmp_path):
    one = _folder(tmp_path, "one", **{f"a{number}": "x" for number in range(400)})
    two = _folder(tmp_path, "two", **{f"b{number}": "x" for number in range(400)})
    found, errors = {}, []

    def scan(folder):
        try:
            found[folder.name] = [file["name"] for file in engine.scan([str(folder)])["files"]]
        except Exception as exc:  # noqa: BLE001 - any error in the thread fails the test.
            errors.append(repr(exc))

    for _ in range(8):
        threads = [threading.Thread(target=scan, args=(folder,)) for folder in (one, two)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        assert not errors
        assert {name[0] for name in found["one"]} == {"a"} and {name[0] for name in found["two"]} == {"b"}
