from __future__ import annotations
from collections import defaultdict
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

PluginTags = dict[str, Any]


@dataclass(kw_only=True)
class CachedWindow:
  window: dict[str, Any]
  _plugin_namespace: ContextVar[str]
  all_tags: defaultdict[str, PluginTags] = field(default_factory=lambda: defaultdict(dict))
  is_closed: bool = False

  def tags_for(self, namespace: str) -> PluginTags:
    return self.all_tags[namespace]

  @property
  def tags(self):
    try:
      return self.all_tags[self._plugin_namespace.get()]
    except LookupError:
      raise LookupError("No plugin namespace is active")
