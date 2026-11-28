from _contextvars import ContextVar
from asyncio import Queue
import asyncio
from collections import defaultdict
import contextvars
from typing import Self

from ._event_types import EventT, EventHandlerT
from .connection import NiriConnection
from .types import CachedWindow


class SniriDaemonBase:
  def __init__(self):
    self._plugin_namespace: ContextVar[str] = contextvars.ContextVar("snirid_plugin_namespace")
    self._event_handlers: defaultdict[str, list[EventHandlerT[Self]]] = defaultdict(list)
    self.command_connection: NiriConnection | None = None
    self.event_connection: NiriConnection | None = None
    self._event_queue: Queue[EventT[Self]] = asyncio.Queue()
    self._cached_windows: dict[int, CachedWindow] = {}
    self._cached_focused_window: CachedWindow | None = None
