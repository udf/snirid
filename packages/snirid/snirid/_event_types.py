from __future__ import annotations
from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Any, Callable, TypeVar

from .types import CachedWindow, PluginTags

TDaemon = TypeVar("TDaemon")


@dataclass(kw_only=True)
class EventHandler[TDaemon]:
  event_name: str
  handler: EventHandlerFn[TDaemon]
  namespace: str


@dataclass(kw_only=True, frozen=True)
class BaseEvent[TDaemon]:
  name: str
  data: Any
  daemon: TDaemon | None = None


@dataclass(kw_only=True, frozen=True)
class NamespacedEvent(BaseEvent[TDaemon]):
  plugin_namespace: str | None = None


@dataclass(kw_only=True, frozen=True)
class NiriEvent(BaseEvent[TDaemon]):
  pass


@dataclass(kw_only=True, frozen=True)
class WindowUpdateEvent(NamespacedEvent[TDaemon]):
  name: str = 'custom:WindowUpdateEvent'
  window_id: int
  data: CachedWindow

  @property
  def window(self):
    return self.data.window

  @property
  def tags(self) -> PluginTags:
    if self.plugin_namespace is not None:
      return self.data.tags_for(self.plugin_namespace)
    return self.data.tags


Event = NiriEvent[TDaemon] | WindowUpdateEvent[TDaemon]
EventHandlerFn = Callable[[Event[TDaemon]], Awaitable[Any]]
