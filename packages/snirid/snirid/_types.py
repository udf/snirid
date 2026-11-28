from __future__ import annotations

from collections import defaultdict
from collections.abc import Awaitable
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar

TDaemon = TypeVar("TDaemon")
PluginTags = dict[str, Any]


@dataclass(kw_only=True)
class CachedWindow:
  window: dict[str, Any]
  _plugin_namespace: ContextVar[str]
  all_tags: defaultdict[str, PluginTags] = field(
    default_factory=lambda: defaultdict(dict)
  )
  is_closed: bool = False

  def tags_for(self, namespace: str) -> PluginTags:
    return self.all_tags[namespace]

  @property
  def tags(self):
    try:
      return self.all_tags[self._plugin_namespace.get()]
    except LookupError:
      raise LookupError("No plugin namespace is active")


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
