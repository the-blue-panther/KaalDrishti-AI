"""Process-wide Swiss Ephemeris configuration and synchronization."""
import os
import threading
from contextlib import contextmanager
from typing import Iterator

import swisseph as swe

EPHEMERIS_LOCK = threading.RLock()
# Backwards-compatible private alias used by older chart_engine modules.
_EPHEMERIS_LOCK = EPHEMERIS_LOCK


@contextmanager
def swiss_ephemeris_session(sid_mode: int = swe.SIDM_LAHIRI) -> Iterator[None]:
    """Serialize access to Swiss Ephemeris' process-global sidereal settings."""
    with EPHEMERIS_LOCK:
        swe.set_sid_mode(sid_mode)
        yield


def set_sid_mode_guard(sid_mode: int = swe.SIDM_LAHIRI) -> None:
    """Set the process-global sidereal mode while holding the shared lock."""
    with EPHEMERIS_LOCK:
        swe.set_sid_mode(sid_mode)


def init_astronomy_engine(ephe_path: str | None = None) -> None:
    """Initialize Swiss Ephemeris without overwriting a caller's ephemeris path."""
    configured_path = ephe_path if ephe_path is not None else os.environ.get("SE_EPHE_PATH")
    with EPHEMERIS_LOCK:
        if configured_path:
            swe.set_ephe_path(configured_path)
        swe.set_sid_mode(swe.SIDM_LAHIRI)


init_astronomy_engine()
