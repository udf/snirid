from collections import defaultdict
from _contextvars import ContextVar
import contextvars

from .types import EventHandler
from .connection import NiriConnection


class SniriDaemonBase:
  def __init__(self):
    self._plugin_namespace: ContextVar[str] = contextvars.ContextVar("snirid_plugin_namespace")
    self._event_handlers: defaultdict[str, list[EventHandler]] = defaultdict(list)
    self.command_connection: NiriConnection | None = None
    self.event_connection: NiriConnection | None = None
