"""
Build a ONE-FILE Windows executable for this project using PyInstaller.

Usage (PowerShell/CMD):
  py setup.py

Output:
  .\\dist\\WaiterApp.exe

Notes:
- This project is a Flask web app (not PyQt). The produced exe runs the server and
  auto-opens the browser (see waiterapp_launcher.py).
- We bundle Flask templates/static so pages render from inside the exe.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from PyInstaller.__main__ import run as pyinstaller_run


def win_add_data(src: Path, dest: str) -> str:
    """
    Build a --add-data argument for Windows where separator is ';'
    Format: SRC;DEST
    """
    return f"{src};{dest}"


def main() -> None:
    project_dir = Path(__file__).resolve().parent
    os.chdir(project_dir)

    # Clean previous builds (optional but avoids stale artifacts)
    for p in ("build", "dist"):
        if (project_dir / p).exists():
            shutil.rmtree(project_dir / p, ignore_errors=True)

    entry = project_dir / "waiterapp_launcher.py"
    if not entry.exists():
        raise FileNotFoundError(f"Missing entry point: {entry}")

    icon_path = project_dir / "app" / "static" / "icons" / "ur.ico"
    if not icon_path.exists():
        raise FileNotFoundError(f"Missing icon: {icon_path}")

    datas = [
        win_add_data(project_dir / "app" / "templates", r"app\templates"),
        win_add_data(project_dir / "app" / "static", r"app\static"),
    ]

    # Keep hidden-imports minimal; add only if PyInstaller misses something.
    hidden_imports = [
        "pymysql",
        "sqlalchemy.dialects.mysql",
        "bcrypt",
        "cryptography",
    ]

    args: list[str] = [
        "--noconfirm",
        "--clean",
        "--onefile",
        "--icon",
        str(icon_path),
        "--name",
        "WaiterApp",
    ]

    for d in datas:
        args += ["--add-data", d]

    for hi in hidden_imports:
        args += ["--hidden-import", hi]

    args.append(str(entry))

    print("Building one-file exe with PyInstaller...")
    print("  Output: .\\dist\\WaiterApp.exe")
    pyinstaller_run(args)


if __name__ == "__main__":
    main()


