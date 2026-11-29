from __future__ import annotations
from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Any, Callable, TypeAlias, TypeVar

from .types import CachedWindow, PluginTags

TDaemon = TypeVar("TDaemon")


@dataclass(kw_only=True)
class EventHandlerT[TDaemon]:
  event_name: str
  handler: EventHandlerFn[TDaemon]
  namespace: str


@dataclass(kw_only=True, frozen=True)
class BaseEventT[TDaemon]:
  name: str
  data: Any
  daemon: TDaemon | None = None


@dataclass(kw_only=True, frozen=True)
class NamespacedEventT(BaseEventT[TDaemon]):
  plugin_namespace: str | None = None


@dataclass(kw_only=True, frozen=True)
class NiriEventT(BaseEventT[TDaemon]):
  pass


@dataclass(kw_only=True, frozen=True)
class WindowUpdateEventT(NamespacedEventT[TDaemon]):
  name: str = 'custom:WindowUpdateEvent'
  window_id: int
  data: CachedWindow
  src_event: NiriEventT[TDaemon] | None = None

  @property
  def window(self):
    return self.data.window

  @property
  def tags(self) -> PluginTags:
    if self.plugin_namespace is not None:
      return self.data.tags_for(self.plugin_namespace)
    return self.data.tags


EventT: TypeAlias = NiriEventT[TDaemon] | WindowUpdateEventT[TDaemon]
EventHandlerFn = Callable[[EventT[TDaemon]], Awaitable[Any]]
