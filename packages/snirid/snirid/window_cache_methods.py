from .daemon_base import SniriDaemonBase
from .types import CachedWindow, NiriEvent, WindowUpdateEvent

WINDOW_UPDATE_EVENT_NAME = 'custom:window_update'


class WindowCacheMethods(SniriDaemonBase):
  def get_cached_window(self, window_id: int):
    return self._cached_windows.get(window_id, None)

  def _handle_window_state_update(self, niri_event: NiriEvent):
    match niri_event:
      case NiriEvent(name='WindowsChanged', data=windows):
        self._cached_windows: dict[int, CachedWindow] = {
          int(window["id"]): CachedWindow(window=window)
          for window in windows
        }
        for window_id, cached_window in self._cached_windows.items():
          self._event_queue.put_nowait(WindowUpdateEvent(window_id=window_id, data=cached_window))

      case NiriEvent(name="WindowOpenedOrChanged", data={"window": updated_window}):
        window_id = int(updated_window["id"])
        if window_id in self._cached_windows:
          self._cached_windows[window_id].window = updated_window
        else:
          self._cached_windows[window_id] = CachedWindow(window=updated_window)
        self._event_queue.put_nowait(
          WindowUpdateEvent(window_id=window_id, data=self._cached_windows[window_id])
        )

      case NiriEvent(name="WindowClosed", data={"id": window_id}):
        self._cached_windows.pop(int(window_id), None)

      case _:
        pass
