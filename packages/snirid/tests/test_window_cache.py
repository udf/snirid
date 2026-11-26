import asyncio

import pytest

import snirid.daemon as daemon_module
from snirid import SniriDaemon, SniridEvent, WindowUpdateEvent
from snirid.types import NiriEvent
from .test_helpers import reassign_daemon_instance, wait_for_call_count, wait_for_plugin_module


def test_window_cache_windows_changed_and_closed():
  daemon = SniriDaemon()
  windows = [
    {
      "id": 11,
      "title": "first",
      "workspace_id": 3
    },
    {
      "id": 12,
      "title": "second",
      "workspace_id": 4
    },
  ]

  daemon._handle_window_state_update(NiriEvent(name="WindowsChanged", data=windows))

  assert daemon.get_cached_window(11).window == windows[0]
  assert daemon.get_cached_window(12).window == windows[1]
  assert daemon.get_cached_window(999) is None

  async def read_updates():
    updates = [await daemon._event_queue.get(), await daemon._event_queue.get()]
    return updates

  updates = asyncio.run(read_updates())
  assert [event.window_id for event in updates] == [11, 12]
  assert all(isinstance(event, WindowUpdateEvent) for event in updates)

  daemon._handle_window_state_update(NiriEvent(name="WindowClosed", data={"id": 11}))
  assert daemon.get_cached_window(11) is None
  assert daemon.get_cached_window(12).window == windows[1]


def test_window_cache_opened_or_changed_updates_existing_window_and_preserves_tags():
  daemon = SniriDaemon()
  original = {"id": 21, "title": "old", "workspace_id": 1}
  updated = {"id": 21, "title": "new", "workspace_id": 2}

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

  async def read_update():
    return await daemon._event_queue.get()

  asyncio.run(read_update())
  update = asyncio.run(read_update())
  assert update.window_id == 21
  assert update.data is cached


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
    yield {"WindowsChanged": [{"id": 31, "title": "before", "workspace_id": 1}]}
    yield {"WindowOpenedOrChanged": {"window": {"id": 31, "title": "after", "workspace_id": 2}}}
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
    await wait_for_call_count(plugin_module, 2)

    assert plugin_module is not None

    assert len(plugin_module.CALLS) == 2
    initial_event, updated_event = plugin_module.CALLS
    assert initial_event.name == "custom:WindowUpdateEvent"
    assert initial_event.data == {"id": 31, "title": "after", "workspace_id": 2}
    assert updated_event.data == {"id": 31, "title": "after", "workspace_id": 2}
    assert initial_event.tags is not None
    assert updated_event.tags is not None
    assert initial_event.tags is updated_event.tags
    assert initial_event.tags["favorite"] is True
    assert updated_event.tags["favorite"] is True

    cached = daemon.get_cached_window(31)
    assert cached is not None
    assert cached.window == updated_event.data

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
