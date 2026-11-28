import logging

from .daemon_base import SniriDaemonBase
from .types import CachedWindow, NiriEvent, WindowUpdateEvent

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

  def _set_focused_window_id(self, new_window_id: int | None):
    if new_window_id is not None and new_window_id not in self._cached_windows:
      logger.warning(f'Ignoring focused window update for uncached window: {new_window_id}')
      return
    old_window_id = self._focused_window_id
    if old_window_id == new_window_id:
      return
    self._focused_window_id = new_window_id
    logger.debug(f'Setting cached focused window to {new_window_id} (prev was {old_window_id})')
    if old_window_id in self._cached_windows:
      self._cached_windows[old_window_id].window['is_focused'] = False
    if new_window_id is not None:
      self._cached_windows[new_window_id].window['is_focused'] = True
    return old_window_id

  def _enqueue_window_update_event(self, window_id: int):
    if window_id not in self._cached_windows:
      logger.error(f'Tried to enqueue window update event for uncached window: {window_id}')
      return
    self._event_queue.put_nowait(
      WindowUpdateEvent(window_id=window_id, data=self._cached_windows[window_id])
    )

  def _handle_window_state_update(self, niri_event: NiriEvent):
    match niri_event:
      case NiriEvent(name='WindowsChanged', data={'windows': windows}):
        self._cached_windows: dict[int, CachedWindow] = {
          int(window["id"]): CachedWindow(window=window)
          for window in windows
        }
        focused_window_id = next(
          (
            window_id for window_id, cached_window in self._cached_windows.items()
            if cached_window.window["is_focused"]
          ),
          None,
        )
        self._set_focused_window_id(focused_window_id)
        logger.debug('Enqueing window update events for ids: %s', self._cached_windows.keys())
        for window_id, cached_window in self._cached_windows.items():
          self._event_queue.put_nowait(WindowUpdateEvent(window_id=window_id, data=cached_window))

      case NiriEvent(name="WindowOpenedOrChanged", data={"window": updated_window}):
        window_id = int(updated_window["id"])
        if window_id in self._cached_windows:
          self._cached_windows[window_id].window = updated_window
        else:
          self._cached_windows[window_id] = CachedWindow(window=updated_window)
        if updated_window["is_focused"]:
          self._set_focused_window_id(window_id)
        elif self._focused_window_id == window_id:
          self._set_focused_window_id(None)
        logger.debug(f'Enqueing window update event for id:{window_id}')
        self._enqueue_window_update_event(window_id)

      case NiriEvent(name="WindowClosed", data={"id": window_id}):
        logger.debug(f'Removing window from cache: id:{window_id}')
        window_id = int(window_id)
        self._cached_windows.pop(window_id, None)
        if self._focused_window_id == window_id:
          self._focused_window_id = None

      case NiriEvent(name="WindowFocusChanged", data={"id": window_id}):
        prev_window_id = self._set_focused_window_id(window_id)
        if prev_window_id is not None:
          self._enqueue_window_update_event(prev_window_id)
        if window_id in self._cached_windows:
          self._enqueue_window_update_event(window_id)

      case NiriEvent(name="WindowFocusTimestampChanged",
                     data={"id": window_id}) if isinstance(window_id, int):
        if window_id not in self._cached_windows:
          logger.warning(
            f'Dropping WindowFocusTimestampChanged update for uncached window: {window_id}'
          )
          return
        self._cached_windows[window_id].window.update(niri_event.data)
        self._enqueue_window_update_event(window_id)

      case NiriEvent(name="WindowUrgencyChanged", data={"id": window_id, "urgent": is_urgent}):
        if window_id not in self._cached_windows:
          logger.warning(f'Dropping WindowUrgencyChanged update for uncached window: {window_id}')
          return
        self._cached_windows[window_id].window["is_urgent"] = is_urgent
        self._enqueue_window_update_event(window_id)

      case NiriEvent(name="WindowLayoutsChanged",
                     data={"changes": changes}) if isinstance(changes, list):
        for window_id, new_layout in changes:
          if window_id not in self._cached_windows:
            logger.warning(f'Dropping WindowLayoutsChanged update for uncached window: {window_id}')
            continue
          self._cached_windows[window_id].window["layout"] = new_layout
          self._enqueue_window_update_event(window_id)

      case _:
        pass
