from .connection import NiriConnection
from .daemon import SniriDaemon
from ._event_types import EventT as SniridEventT, NiriEventT, WindowUpdateEventT
from .event_types import SniridEvent, NiriEvent, WindowUpdateEvent
from .instance import snirid
from .types import CachedWindow

__all__ = [
  "NiriConnection",
  "SniriDaemon",
  "snirid",
  # Generic types
  "SniridEventT",
  "NiriEventT",
  "WindowUpdateEventT",
  # Concrete types
  "SniridEvent",
  "NiriEvent",
  "WindowUpdateEvent",
  "CachedWindow"
]
