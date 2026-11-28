from ._event_types import EventT, NiriEventT, WindowUpdateEventT
from .daemon import SniriDaemon

NiriEvent = NiriEventT[SniriDaemon]
WindowUpdateEvent = WindowUpdateEventT[SniriDaemon]
type SniridEvent = EventT[SniriDaemon]
