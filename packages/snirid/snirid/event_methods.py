from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Self

from .daemon_base import SniriDaemonBase
from .types import BaseEvent, CustomEvent, Event, EventHandler, EventHandlerFn, InternalEvent

logger = logging.getLogger('snirid.event')


class EventHandlerMethods(SniriDaemonBase):
  def on(
    self, event_name_or_class: str | CustomEvent
  ) -> Callable[
    [EventHandlerFn[Self]],
    EventHandlerFn[Self],
  ]:
    match event_name_or_class:
      case str():
        event_name = event_name_or_class
        if not event_name:
          raise ValueError('Missing event name')
      case type() if issubclass(event_name_or_class, BaseEvent):
        event_name = getattr(event_name_or_class, 'name', None)
        if not isinstance(event_name, str) or not event_name:
          raise TypeError(f'Invalid event type (missing name): {event_name_or_class}')
      case BaseEvent():
        raise TypeError('Event instances are not accepted; pass the event class or an event name')
      case _:
        raise TypeError(f'Invalid event type: {type(event_name_or_class)}')

    def decorator(handler: EventHandlerFn[Self]) -> EventHandlerFn[Self]:
      registration = EventHandler(
        event_name=event_name,
        handler=handler,
        namespace=self._plugin_namespace.get(),
      )
      self._event_handlers[event_name].append(registration)

      return handler

    return decorator

  async def _dispatch_event(self: Self, event: InternalEvent):
    if not self.command_connection:
      raise RuntimeError('Tried to dispatch event while command connection is missing/unset')
    for handler in self._event_handlers[event.name]:
      dispatch_event = Event.from_internal_event(
        event=event, conn=self.command_connection, daemon=self, namespace=handler.namespace
      )
      token = self._plugin_namespace.set(handler.namespace)
      try:
        await handler.handler(dispatch_event)
      except asyncio.CancelledError:
        raise
      except Exception:
        logger.exception(
          f"Error calling {event.name} handler [{handler.namespace}] {handler.handler.__name__}",
        )
      finally:
        self._plugin_namespace.reset(token)
