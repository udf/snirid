import asyncio
from asyncio.locks import Event
import logging
from os import PathLike
import signal
from types import ModuleType

from .connection import NiriConnection
from .event_methods import EventHandlerMethods
from .plugin_methods import PluginMethods
from .types import Event as EventType, NiriEvent
from .window_cache_methods import WindowCacheMethods

logger = logging.getLogger('snirid.daemon')


class SniriDaemon(PluginMethods, EventHandlerMethods, WindowCacheMethods):
  def __init__(self):
    super().__init__()
    self._stop_event: Event = asyncio.Event()
    self.command_connection: NiriConnection | None = None
    self.event_connection: NiriConnection | None = None
    self._plugin_modules: list[ModuleType] = []

  async def _close_connections(self):
    if self.command_connection:
      await self.command_connection.close()
      self.command_connection = None
    if self.event_connection:
      await self.event_connection.close()
      self.event_connection = None

  async def run(self, *, plugin_dirs: list[str | PathLike[str]], socket_path: str | PathLike[str]):
    logger.info('Starting connections')
    self.command_connection = await NiriConnection(socket_path).open()
    self.event_connection = await NiriConnection(socket_path).open()

    self._plugin_modules = self._load_plugin_modules(plugin_dirs)

    loop = asyncio.get_running_loop()
    signal_handlers = []
    for sig in (signal.SIGINT, signal.SIGTERM):
      try:
        signal_handlers.append((sig, loop.add_signal_handler(sig, self._stop_event.set)))
      except NotImplementedError:
        pass

    try:
      niri_event_task = asyncio.create_task(self._niri_event_loop())
      dispatch_task = asyncio.create_task(self._dispatch_events_loop())
      stop_task = asyncio.create_task(self._stop_event.wait())
      done, pending = await asyncio.wait(
        (niri_event_task, dispatch_task, stop_task),
        return_when=asyncio.FIRST_COMPLETED,
      )
      for completed_task in done:
        await completed_task
      for task in pending:
        task.cancel()
      await asyncio.gather(*pending, return_exceptions=True)
    finally:
      for sig, handler in signal_handlers:
        loop.remove_signal_handler(sig)
      await self._close_connections()

  async def command(self, payload: dict | str):
    if not self.command_connection:
      raise RuntimeError('Can\'t run command when command connection is unset')
    return await self.command_connection.command(payload)

  async def _niri_event_loop(self):
    if not self.event_connection:
      raise RuntimeError('Tried to run event loop while event connection is missing/unset')
    async for event in self.event_connection.iter_event_stream():
      if not isinstance(event, dict):
        logger.warning('Dropping non-dict event from Niri: {event!r}')
        continue
      for name, data in event.items():
        event = NiriEvent(name=name, data=data)
        self._event_queue.put_nowait(event)
        try:
          self._handle_window_state_update(event)
        except asyncio.CancelledError:
          raise
        except Exception:
          logger.exception(f"Error handling window update event: {event}")

  async def _dispatch_events_loop(self):
    while True:
      await self._dispatch_event(await self._event_queue.get())


type SniridEvent = EventType[SniriDaemon]
__all__ = ["SniriDaemon", "SniridEvent"]
