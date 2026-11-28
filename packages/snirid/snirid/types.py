from __future__ import annotations

from collections import defaultdict
from collections.abc import Awaitable
from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar

from .connection import NiriConnection

TDaemon = TypeVar("TDaemon")
PluginTags = dict[str, Any]

@dataclass(kw_only=True)
class CachedWindow:
  window: dict[str, Any]
  all_tags: defaultdict[str, PluginTags] = field(default_factory=lambda: defaultdict(dict))
  is_closed: bool = False


@dataclass(kw_only=True)
class EventHandler[TDaemon]:
  event_name: str
  handler: EventHandlerFn[TDaemon]
  namespace: str


@dataclass(kw_only=True)
class BaseEvent:
  name: str
  data: Any


@dataclass(kw_only=True)
class NiriEvent(BaseEvent):
  pass


@dataclass(kw_only=True)
class WindowUpdateEvent(BaseEvent):
  name: str = 'custom:WindowUpdateEvent'
  window_id: int
  data: CachedWindow


CustomEvent = type[WindowUpdateEvent]
InternalEvent = NiriEvent | WindowUpdateEvent


@dataclass(kw_only=True, frozen=True)
class Event[TDaemon]:
  name: str
  data: Any

  daemon: TDaemon
  conn: NiriConnection
  tags: None | PluginTags

  @classmethod
  def from_internal_event(cls, event: InternalEvent, namespace: str, conn: NiriConnection, daemon: TDaemon):
    match event:
      case NiriEvent(name=name, data=cached_window):
        return cls(name=name, data=cached_window, conn=conn, daemon=daemon, tags=None)
      case WindowUpdateEvent(name=name, data=cached_window):
        return cls(name=name, data=cached_window.window, conn=conn, daemon=daemon, tags=cached_window.all_tags[namespace])
      case _:
        raise TypeError(f'Unknown event type: {type(event)}')

  def command(self, payload: dict | str):
    return self.conn.command(payload)


EventHandlerFn = Callable[[Event[TDaemon]], Awaitable[Any]]
