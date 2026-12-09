"""PyInstaller entry point: the packaged app runs the same main() as `python -m ajolomonitor`.

Build (see .github/workflows/release.yml):
    pyinstaller --onefile --name ajolomonitor --add-data "ajolomonitor/web<sep>ajolomonitor/web" \
        --icon assets/icon.ico packaging/entry.py
where <sep> is ";" on Windows and ":" elsewhere.
"""

from __future__ import annotations

import sys

from ajolomonitor.cli import main

sys.exit(main())
