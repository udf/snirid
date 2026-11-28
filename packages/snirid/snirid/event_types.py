from ._event_types import (
    Event as _Event,
    NiriEvent as _NiriEvent,
    WindowUpdateEvent as _WindowUpdateEvent,
)
from .daemon import SniriDaemon

NiriEvent = _NiriEvent
WindowUpdateEvent = _WindowUpdateEvent
type SniridEvent = _Event[SniriDaemon]
