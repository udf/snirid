import dataclasses
import logging
from typing import Self
import copy

from ._event_types import NiriEventT, WindowUpdateEventT
from .daemon_base import SniriDaemonBase
from .types import CachedWindow

WINDOW_UPDATE_EVENT_NAME = 'custom:window_update'
logger = logging.getLogger('snirid.window_cache')


class WindowCacheMethods(SniriDaemonBase):
  def get_cached_window(self, window_id: int):
    return self._cached_windows.get(window_id, None)

  def get_cached_window_tags(self, window_id: int):
    cached_window = self._cached_windows.get(window_id, None)
    if not cached_window:
      return
    return cached_window.all_tags[self._plugin_namespace.get()]

  def _set_cached_focused_window(self, new_window: CachedWindow | None):
    if new_window is not None and new_window.window["id"] not in self._cached_windows:
      logger.warning(f'Ignoring focused window update for uncached window: {new_window}')
      return
    old_window = self._cached_focused_window
    if old_window == new_window:
      return new_window
    self._cached_focused_window = new_window
    logger.debug(f'Setting cached focused window to {new_window} (prev was {old_window})')
    if old_window is not None:
      old_window.window['is_focused'] = False
    if new_window is not None:
      new_window.window['is_focused'] = True
    return old_window

  def get_cached_focused_window(self) -> CachedWindow | None:
    return self._cached_focused_window

  def get_cached_focused_window_id(self) -> int | None:
    if not self._cached_focused_window:
      return None
    return int(self._cached_focused_window.window['id'])

  def _enqueue_window_update_event(self, src_event: NiriEventT[Self], cached_window: CachedWindow):
    self._event_queue.put_nowait(
      WindowUpdateEventT(
        daemon=self,
        src_event=src_event,
        window_id=cached_window.window['id'],
        data=dataclasses.replace(cached_window, window=cached_window.window.copy())
      )
    )

  def _handle_window_state_update(self, niri_event: NiriEventT[Self]):
    match niri_event:
      case NiriEventT(name='WindowsChanged', data={'windows': windows}):
        self._cached_windows: dict[int, CachedWindow] = {
          int(window["id"]): CachedWindow(window=window, _plugin_namespace=self._plugin_namespace)
          for window in windows
        }
        focused_window = next(
          (
            cached_window
            for cached_window in self._cached_windows.values() if cached_window.window["is_focused"]
          ),
          None,
        )
        self._set_cached_focused_window(focused_window)
        logger.debug('Enqueing window update events for ids: %s', self._cached_windows.keys())
        for cached_window in self._cached_windows.values():
          self._enqueue_window_update_event(niri_event, cached_window)

      case NiriEventT(name="WindowOpenedOrChanged", data={"window": updated_window}):
        window_id = int(updated_window["id"])
        if window_id in self._cached_windows:
          self._cached_windows[window_id].window = updated_window
        else:
          self._cached_windows[window_id] = CachedWindow(
            window=updated_window, _plugin_namespace=self._plugin_namespace
          )
        prev_focused_window: CachedWindow | None = None
        if updated_window["is_focused"]:
          prev_focused_window = self._set_cached_focused_window(self._cached_windows[window_id])
        elif self.get_cached_focused_window_id() == window_id:
          self._set_cached_focused_window(None)
        if prev_focused_window is not None:
          self._enqueue_window_update_event(niri_event, prev_focused_window)
        logger.debug(f'Enqueing window update event for id:{window_id}')
        self._enqueue_window_update_event(niri_event, self._cached_windows[window_id])

      case NiriEventT(name="WindowClosed", data={"id": window_id}):
        logger.debug(f'Removing window from cache: id:{window_id}')
        window_id = int(window_id)
        cached_window = self._cached_windows.get(window_id, None)
        if cached_window is None:
          logger.warning(f'Dropping WindowClosed for uncached window: {window_id}')
          return
        cached_window.is_closed = True
        self._enqueue_window_update_event(niri_event, cached_window)
        self._cached_windows.pop(window_id, None)

      case NiriEventT(name="WindowFocusChanged", data={"id": window_id}):
        cached_window = self._cached_windows.get(window_id, None)
        if window_id is not None and cached_window is None:
          logger.warning(f'Window focus changed to uncached window: {window_id}')
          return
        prev_focused_window = self._set_cached_focused_window(cached_window)
        if prev_focused_window is not None:
          self._enqueue_window_update_event(niri_event, prev_focused_window)
        if cached_window is not None:
          self._enqueue_window_update_event(niri_event, cached_window)

      case NiriEventT(name="WindowFocusTimestampChanged",
                      data={"id": window_id}) if isinstance(window_id, int):
        cached_window = self._cached_windows.get(window_id, None)
        if cached_window is None:
          logger.warning(
            f'Dropping WindowFocusTimestampChanged update for uncached window: {window_id}'
          )
          return
        cached_window.window.update(niri_event.data)
        self._enqueue_window_update_event(niri_event, cached_window)

      case NiriEventT(name="WindowUrgencyChanged", data={"id": window_id, "urgent": is_urgent}):
        cached_window = self._cached_windows.get(window_id, None)
        if cached_window is None:
          logger.warning(f'Dropping WindowUrgencyChanged update for uncached window: {window_id}')
          return
        cached_window.window["is_urgent"] = is_urgent
        self._enqueue_window_update_event(niri_event, cached_window)

      case NiriEventT(name="WindowLayoutsChanged",
                      data={"changes": changes}) if isinstance(changes, list):
        for window_id, new_layout in changes:
          cached_window = self._cached_windows.get(window_id, None)
          if cached_window is None:
            logger.warning(f'Dropping WindowLayoutsChanged update for uncached window: {window_id}')
            continue
          cached_window.window["layout"] = new_layout
          self._enqueue_window_update_event(niri_event, cached_window)

      case _:
        pass
