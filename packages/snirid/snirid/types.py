from __future__ import annotations

from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Any, Callable, TypeVar

from .connection import NiriConnection

TDaemon = TypeVar("TDaemon")


@dataclass
class EventHandler[TDaemon]:
  event_name: str
  handler: EventHandlerFn[TDaemon]
  namespace: str


@dataclass
class RawEvent:
  name: str
  data: Any


@dataclass
class Event[TDaemon]:
  name: str
  data: Any
  conn: NiriConnection
  daemon: TDaemon

  @classmethod
  def from_raw_event(cls, raw_event: RawEvent, conn: NiriConnection, daemon: TDaemon):
    return cls(name=raw_event.name, data=raw_event.data, conn=conn, daemon=daemon)

  def command(self, payload: dict | str):
    return self.conn.command(payload)


EventHandlerFn = Callable[[Event[TDaemon]], Awaitable[Any]]
