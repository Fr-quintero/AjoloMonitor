"""Shapes of the data AjoloMonitor passes around, for type checking (plain dicts at runtime).

Most readings go to the page as JSON, so they stay dicts; the ones several modules share
are described here. `Json` is for the looser ones.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Protocol, TypedDict

Json = Dict[str, Any]  # a JSON-like dict: what the sources send to the page


class Source(Protocol):
    """Anything the sampler reads once a second (see server.start_sampler)."""

    name: str

    def read(self) -> Any: ...


class Check(TypedDict):
    """One line of the PC window's Status tab."""

    id: str
    status: str  # "ok", "warn", "error" or "info"
    title: str
    detail: str
    action: Optional[Dict[str, str]]  # {"id", "label"} of the button, if any
