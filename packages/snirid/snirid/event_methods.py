from __future__ import annotations
import asyncio
from collections.abc import Awaitable, Callable
import dataclasses
import logging
from typing import Self, TypeVar, cast, get_origin, overload

from ._event_types import (
  BaseEventT,
  EventT,
  EventHandlerT,
  EventHandlerFn,
  NamespacedEventT,
  NiriEventT,
)
from .daemon_base import SniriDaemonBase

TEvent = TypeVar('TEvent', bound=object)

logger = logging.getLogger('snirid.event')


class EventHandlerMethods(SniriDaemonBase):
  @overload
  def on(
    self, event_name_or_class: str
  ) -> Callable[
    [Callable[[NiriEventT[Self]], Awaitable[object]]],
    Callable[[NiriEventT[Self]], Awaitable[object]],
  ]:
    ...

  @overload
  def on(
    self, event_name_or_class: type[TEvent]
  ) -> Callable[
    [Callable[[TEvent], Awaitable[object]]],
    Callable[[TEvent], Awaitable[object]],
  ]:
    ...

  def on(self, event_name_or_class: object) -> Callable[..., Callable[..., Awaitable[object]]]:
    event_origin = cast(object | None, get_origin(event_name_or_class))
    if event_origin is not None:
      event_name_or_class = event_origin

    match event_name_or_class:
      case str():
        event_name = event_name_or_class
        if not event_name:
          raise ValueError('Missing event name')
      case BaseEventT():
        raise TypeError('Event instances are not accepted')
      case type() if issubclass(event_name_or_class, BaseEventT):
        event_name = getattr(event_name_or_class, 'name', None)
        if not isinstance(event_name, str) or not event_name:
          raise TypeError(f'Invalid event type (missing name): {event_name_or_class}')
      case _:
        raise TypeError(f'Invalid event type: {type(event_name_or_class)}')

    def decorator(handler: Callable[..., Awaitable[object]]) -> Callable[..., Awaitable[object]]:
      registration = EventHandlerT(
        event_name=event_name,
        handler=cast(EventHandlerFn[Self], handler),
        namespace=self._plugin_namespace.get(),
      )
      self._event_handlers[event_name].append(registration)

      return handler

    return decorator

  async def _dispatch_event(self: Self, event: EventT[Self]):
    if not self.command_connection:
      raise RuntimeError('Tried to dispatch event while command connection is missing/unset')
    dispatch_event = event
    for handler in self._event_handlers[event.name]:
      token = self._plugin_namespace.set(handler.namespace)
      if isinstance(event, NamespacedEventT):
        dispatch_event = dataclasses.replace(event, plugin_namespace=handler.namespace)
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
