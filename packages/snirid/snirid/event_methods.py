from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Self

from .daemon_base import SniriDaemonBase
from .types import Event, EventHandler, EventHandlerFn, RawEvent

logger = logging.getLogger('snirid.event')


class EventHandlerMethods(SniriDaemonBase):
  def on(self, event_name: str) -> Callable[
    [EventHandlerFn[Self]],
    EventHandlerFn[Self],
  ]:
    def decorator(handler: EventHandlerFn[Self]) -> EventHandlerFn[Self]:
      registration = EventHandler(
        event_name,
        handler,
        self._plugin_namespace.get(),
      )
      self._event_handlers[event_name].append(registration)

      return handler

    return decorator

  # TODO: filtering

  async def _dispatch_event(self: Self, raw_event: RawEvent):
    if not self.command_connection:
      raise RuntimeError('Tried to dispatch event while command connection is missing/unset')
    for handler in self._event_handlers[raw_event.name]:
      event = Event.from_raw_event(raw_event=raw_event, conn=self.command_connection, daemon=self)
      try:
        await handler.handler(event)
      except asyncio.CancelledError:
        raise
      except Exception:
        logger.exception(
          f"Error calling niri:{raw_event.name} handler {handler.handler.__name__}",
        )
