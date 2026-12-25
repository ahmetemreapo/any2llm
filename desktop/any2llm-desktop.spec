# Build with: pyinstaller desktop/any2llm-desktop.spec
import sys
import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

here = Path(SPECPATH)
version = tomllib.loads((here.parent / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]

analysis = Analysis(
    [str(here / "launcher.py")],
    pathex=[str(here)],
    datas=[*collect_data_files("any2llm"), (str(here / "any2llm_desktop" / "ui"), "any2llm_desktop/ui")],
    hiddenimports=[*collect_submodules("any2llm"), *collect_submodules("any2llm_desktop")],
    excludes=["tkinter", "pytest", "numpy", "gi", "PySide6.QtDataVisualization", "PySide6.QtCharts"],
)
exe = EXE(
    PYZ(analysis.pure), analysis.scripts, [], exclude_binaries=True,
    name="any2llm", console=False, upx=False,
)
folder = COLLECT(exe, analysis.binaries, analysis.datas, name="any2llm", upx=False)
if sys.platform == "darwin":
    BUNDLE(
        folder, name="any2llm.app", bundle_identifier="io.github.ahmetemreapo.any2llm", version=version,
        info_plist={"NSHighResolutionCapable": True},
    )
