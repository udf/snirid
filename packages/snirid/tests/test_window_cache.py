import asyncio

import pytest
from snirid import NiriEvent, SniriDaemon, SniridEvent, WindowUpdateEvent, WindowUpdateEventT
import snirid.daemon as daemon_module

from .test_helpers import (
  reassign_daemon_instance,
  wait_for_call_count,
  wait_for_plugin_module,
  wait_for_queue_item,
)


def make_window(window_id, *, title=None, is_focused=False, is_urgent=False):
  return {
    "id": window_id,
    "title": title or f"window-{window_id}",
    "app_id": "Alacritty",
    "pid": 1000 + window_id,
    "workspace_id": 1,
    "is_focused": is_focused,
    "is_floating": False,
    "is_urgent": is_urgent,
  }


def test_windows_changed_populates_cache_and_enqueues_updates():
  daemon = SniriDaemon()
  windows = [
    make_window(11, is_focused=False),
    make_window(12, is_focused=True),
  ]

  daemon._handle_window_state_update(
    NiriEvent(daemon=daemon, name="WindowsChanged", data={"windows": windows})
  )

  assert daemon.get_cached_window(11).window == windows[0]
  assert daemon.get_cached_window(12).window == windows[1]
  assert daemon.get_cached_window(999) is None
  assert daemon.get_cached_focused_window_id() == 12

  async def read_updates():
    return [
      await wait_for_queue_item(daemon._event_queue),
      await wait_for_queue_item(daemon._event_queue),
    ]

  updates = asyncio.run(read_updates())
  assert [event.window_id for event in updates] == [11, 12]
  assert all(isinstance(event, WindowUpdateEventT) for event in updates)


def test_opened_or_changed_updates_existing_window_and_preserves_tags():
  daemon = SniriDaemon()
  original = make_window(21, title="old")
  updated = make_window(21, title="new", is_focused=True)

  daemon._handle_window_state_update(
    NiriEvent(name="WindowOpenedOrChanged", data={"window": original})
  )
  cached = daemon.get_cached_window(21)
  cached.all_tags["example_plugin.py"]["favorite"] = True

  daemon._handle_window_state_update(
    NiriEvent(name="WindowOpenedOrChanged", data={"window": updated})
  )

  assert daemon.get_cached_window(21) is cached
  assert cached.window == updated
  assert cached.all_tags["example_plugin.py"]["favorite"] is True
  assert daemon.get_cached_focused_window_id() == 21


def test_window_closed_removes_window_and_sets_focus_cache_is_closed_flag():
  daemon = SniriDaemon()
  window = make_window(22, is_focused=True)
  daemon._handle_window_state_update(NiriEvent(name="WindowsChanged", data={"windows": [window]}))

  daemon._handle_window_state_update(NiriEvent(name="WindowClosed", data={"id": 22}))

  assert daemon.get_cached_window(22) is None
  assert daemon.get_cached_focused_window_id() == 22
  assert daemon.get_cached_focused_window().is_closed


def test_focus_timestamp_urgency_and_layout_events_update_cache():
  daemon = SniriDaemon()
  window_23 = make_window(23, is_focused=True)
  window_24 = make_window(24)
  daemon._handle_window_state_update(
    NiriEvent(name="WindowsChanged", data={"windows": [window_23, window_24]})
  )

  async def drain_updates():
    updates = []
    while not daemon._event_queue.empty():
      updates.append(await wait_for_queue_item(daemon._event_queue))
    return updates

  initial_updates = asyncio.run(drain_updates())
  assert [event.window_id for event in initial_updates] == [23, 24]

  daemon._handle_window_state_update(NiriEvent(name="WindowFocusChanged", data={"id": 24}))
  assert daemon.get_cached_focused_window_id() == 24
  assert daemon.get_cached_window(23).window["is_focused"] is False
  assert daemon.get_cached_window(24).window["is_focused"] is True

  async def read_two_updates():
    return [
      await wait_for_queue_item(daemon._event_queue),
      await wait_for_queue_item(daemon._event_queue),
    ]

  focus_updates = asyncio.run(read_two_updates())
  assert [event.window_id for event in focus_updates] == [23, 24]
  assert all(isinstance(event, WindowUpdateEventT) for event in focus_updates)

  daemon._handle_window_state_update(
    NiriEvent(
      name="WindowFocusTimestampChanged",
      data={
        "id": 23,
        "focus_timestamp": {
          "secs": 12,
          "nanos": 34
        }
      },
    )
  )
  assert daemon.get_cached_window(23).window["focus_timestamp"] == {
    "secs": 12,
    "nanos": 34,
  }
  timestamp_update = asyncio.run(wait_for_queue_item(daemon._event_queue))
  assert timestamp_update.window_id == 23
  assert isinstance(timestamp_update, WindowUpdateEventT)

  daemon._handle_window_state_update(
    NiriEvent(name="WindowUrgencyChanged", data={
      "id": 24,
      "urgent": True
    })
  )
  assert daemon.get_cached_window(24).window["is_urgent"] is True
  urgency_update = asyncio.run(wait_for_queue_item(daemon._event_queue))
  assert urgency_update.window_id == 24
  assert isinstance(urgency_update, WindowUpdateEventT)

  layout = {
    "pos_in_scrolling_layout": [2, 1],
    "tile_size": [1277.0, 1404.0],
    "window_size": [1271, 1398],
  }
  daemon._handle_window_state_update(
    NiriEvent(name="WindowLayoutsChanged", data={"changes": [(23, layout), (24, layout)]})
  )
  assert daemon.get_cached_window(23).window["layout"] == layout
  assert daemon.get_cached_window(24).window["layout"] == layout

  async def read_layout_updates():
    return [
      await wait_for_queue_item(daemon._event_queue),
      await wait_for_queue_item(daemon._event_queue),
    ]

  layout_updates = asyncio.run(read_layout_updates())
  assert [event.window_id for event in layout_updates] == [23, 24]
  assert all(isinstance(event, WindowUpdateEventT) for event in layout_updates)


def test_uncached_timestamp_urgency_and_layout_updates_are_dropped():
  daemon = SniriDaemon()

  daemon._handle_window_state_update(
    NiriEvent(
      name="WindowFocusTimestampChanged",
      data={
        "id": 999,
        "focus_timestamp": {
          "secs": 1,
          "nanos": 2
        }
      },
    )
  )
  daemon._handle_window_state_update(
    NiriEvent(name="WindowUrgencyChanged", data={
      "id": 999,
      "urgent": True
    })
  )
  daemon._handle_window_state_update(
    NiriEvent(name="WindowLayoutsChanged", data={"changes": [(999, {
      "tile_size": [1, 1]
    })]})
  )

  assert daemon.get_cached_window(999) is None


class WindowUpdateFakeNiriConnection:
  instances: list["WindowUpdateFakeNiriConnection"] = []

  def __init__(self, socket_path):
    self.socket_path = socket_path
    self.closed = False
    self.instances.append(self)

  async def open(self):
    return self

  async def close(self):
    self.closed = True

  async def iter_event_stream(self):
    yield {
      "WindowsChanged": {
        "windows": [
          make_window(31, title="before", is_focused=True),
          make_window(32, title="second")
        ]
      }
    }
    yield {"WindowOpenedOrChanged": {"window": make_window(31, title="after", is_focused=True)}}
    yield {"WindowFocusChanged": {"id": 32}}
    yield {"WindowFocusTimestampChanged": {"id": 32, "focus_timestamp": {"secs": 1, "nanos": 2}}}
    yield {"WindowUrgencyChanged": {"id": 32, "urgent": True}}
    yield {
      "WindowLayoutsChanged": {
        "changes": [[31, {
          "tile_size": [900, 600]
        }], [32, {
          "tile_size": [800, 500]
        }]]
      }
    }
    yield {"WindowClosed": {"id": 31}}
    await asyncio.Event().wait()


def test_window_update_event_can_be_registered_with_decorator(tmp_path, monkeypatch):
  daemon = reassign_daemon_instance(monkeypatch)
  WindowUpdateFakeNiriConnection.instances = []

  plugin = tmp_path / "window_update_plugin.py"
  plugin.write_text(
    """
from snirid import snirid, WindowUpdateEvent

CALLS = []

@snirid.on(WindowUpdateEvent)
async def handle_window_update(event):
  CALLS.append(event)
  if len(CALLS) == 1:
    event.tags["favorite"] = True
""".strip() + "\n",
    encoding="utf-8",
  )

  monkeypatch.setattr(daemon_module, "NiriConnection", WindowUpdateFakeNiriConnection)

  async def exercise_daemon():
    run_task = asyncio.create_task(
      daemon.run(plugin_dirs=[tmp_path], socket_path="/fake/niri.sock")
    )

    plugin_module = await wait_for_plugin_module(daemon, "CALLS")
    await wait_for_call_count(plugin_module, 9)

    assert plugin_module is not None

    assert len(plugin_module.CALLS) >= 9
    initial_event, *updated_events = plugin_module.CALLS
    assert initial_event.name == "custom:WindowUpdateEvent"
    assert {event.window["id"] for event in plugin_module.CALLS} == {31, 32}
    calls_for_31 = [event for event in plugin_module.CALLS if event.window["id"] == 31]
    calls_for_32 = [event for event in plugin_module.CALLS if event.window["id"] == 32]
    assert calls_for_31
    assert calls_for_32
    assert all(event.tags is calls_for_31[0].tags for event in calls_for_31)
    assert all(event.tags is calls_for_32[0].tags for event in calls_for_32)
    assert initial_event.tags is not None
    assert initial_event.tags["favorite"] is True

    cached = daemon.get_cached_window(32)
    assert cached is not None
    assert cached.window["is_urgent"] is True
    assert cached.window["layout"] == {"tile_size": [800, 500]}
    assert daemon.get_cached_window(31) is None

    daemon._stop_event.set()
    await run_task

  asyncio.run(exercise_daemon())

  assert len(WindowUpdateFakeNiriConnection.instances) == 2
  assert all(connection.closed for connection in WindowUpdateFakeNiriConnection.instances)


def test_window_update_event_registration_rejects_instances():
  daemon = SniriDaemon()

  with pytest.raises(TypeError, match="Event instances are not accepted"):
    daemon.on(WindowUpdateEvent(window_id=0, data=None))


def test_window_update_event_registration_accepts_class():
  daemon = SniriDaemon()
  token = daemon._plugin_namespace.set("test")
  try:

    @daemon.on(WindowUpdateEvent)
    async def handle_window_update(event: SniridEvent):
      pass

    assert daemon._event_handlers["custom:WindowUpdateEvent"]
  finally:
    daemon._plugin_namespace.reset(token)


def test_string_event_registration_accepts_name():
  daemon = SniriDaemon()
  token = daemon._plugin_namespace.set("test")
  try:

    @daemon.on("TestEvent")
    async def handle_test_event(event):
      pass

    assert daemon._event_handlers["TestEvent"]
  finally:
    daemon._plugin_namespace.reset(token)


def test_windows_changed_without_focused_window_clears_cached_focus():
  daemon = SniriDaemon()
  daemon._handle_window_state_update(
    NiriEvent(name="WindowsChanged", data={"windows": [make_window(51, is_focused=True)]})
  )

  assert daemon.get_cached_focused_window_id() == 51
  assert daemon.get_cached_window(51).window["is_focused"] is True

  daemon._handle_window_state_update(
    NiriEvent(name="WindowsChanged", data={"windows": [make_window(52, is_focused=False)]})
  )

  assert daemon.get_cached_focused_window_id() is None
  assert daemon.get_cached_window(51) is None
  assert daemon.get_cached_window(52).window["is_focused"] is False


def test_opened_or_changed_with_unfocused_window_clears_cached_focus():
  daemon = SniriDaemon()
  daemon._handle_window_state_update(
    NiriEvent(name="WindowsChanged", data={"windows": [make_window(61, is_focused=True)]})
  )

  assert daemon.get_cached_focused_window_id() == 61
  assert daemon.get_cached_window(61).window["is_focused"] is True

  daemon._handle_window_state_update(
    NiriEvent(
      name="WindowOpenedOrChanged",
      data={"window": make_window(61, title="now unfocused", is_focused=False)},
    )
  )

  assert daemon.get_cached_focused_window_id() is None
  assert daemon.get_cached_window(61).window["title"] == "now unfocused"
  assert daemon.get_cached_window(61).window["is_focused"] is False
