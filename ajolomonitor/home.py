"""The app's own folder (AJOLOCODE fork, Fase 4: the name changed to AjoloMonitor).

Settings, paired phones, keys and caches live in ~/.ajolomonitor. A folder from before the
rename (~/.sparescreen) is copied once — settings, pairing and the .env keep working — and the
old one is left alone (it's nobody's business of ours to delete it).
"""

from __future__ import annotations

import shutil
from pathlib import Path

HOME = Path.home() / ".ajolomonitor"
OLD = Path.home() / ".sparescreen"


def migrate() -> None:
    """Copies ~/.sparescreen into ~/.ajolomonitor the first time, if the new one is missing."""
    try:
        if HOME.exists() or not OLD.exists():
            return
        shutil.copytree(OLD, HOME)
    except OSError:  # read-only profile, odd permissions: the app starts with defaults
        pass
