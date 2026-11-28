import asyncio

import snirid.daemon as daemon_module

from .test_helpers import reassign_daemon_instance, wait_for_plugin_module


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


class CacheStateFakeNiriConnection:
  instances: list["CacheStateFakeNiriConnection"] = []

  def __init__(self, socket_path):
    self.socket_path = socket_path
    self.closed = False
    self.gates = [asyncio.Event() for _ in range(7)]
    self.instances.append(self)

  async def open(self):
    return self

  async def close(self):
    self.closed = True

  async def iter_event_stream(self):
    yield {
      "WindowsChanged": {
        "windows": [
          make_window(41, title="initial-41", is_focused=True),
          make_window(42, title="initial-42"),
        ]
      }
    }
    await self.gates[0].wait()
    yield {
      "WindowOpenedOrChanged": {
        "window": make_window(41, title="updated-41", is_focused=True)
      }
    }
    await self.gates[1].wait()
    yield {"WindowFocusChanged": {"id": 42}}
    await self.gates[2].wait()
    yield {
      "WindowFocusTimestampChanged": {
        "id": 42,
        "focus_timestamp": {
          "secs": 12,
          "nanos": 34
        },
      }
    }
    await self.gates[3].wait()
    yield {"WindowUrgencyChanged": {"id": 42, "urgent": True}}
    await self.gates[4].wait()
    yield {
      "WindowLayoutsChanged": {
        "changes": [
          (41, {
            "tile_size": [800, 600]
          }),
          (42, {
            "tile_size": [900, 700]
          }),
        ]
      }
    }
    await self.gates[5].wait()
    yield {"WindowClosed": {"id": 41}}
    await self.gates[6].wait()
    await asyncio.Event().wait()


def test_regular_handlers_observe_updated_window_cache(tmp_path, monkeypatch):
  daemon = reassign_daemon_instance(monkeypatch)
  CacheStateFakeNiriConnection.instances = []

  plugin = tmp_path / "cache_state_plugin.py"
  plugin.write_text(
    """
import copy

from snirid import snirid

CALLS = {}


def record(event):
  CALLS[event.name] = {
    "windows": {
      window_id: copy.deepcopy(cached.window)
      for window_id, cached in snirid._cached_windows.items()
    },
    "focused_window_id": snirid.get_cached_focused_window_id(),
  }


@snirid.on("WindowsChanged")
async def handle_windows_changed(event):
  record(event)


@snirid.on("WindowOpenedOrChanged")
async def handle_opened_or_changed(event):
  record(event)


@snirid.on("WindowFocusChanged")
async def handle_focus_changed(event):
  record(event)


@snirid.on("WindowFocusTimestampChanged")
async def handle_focus_timestamp_changed(event):
  record(event)


@snirid.on("WindowUrgencyChanged")
async def handle_urgency_changed(event):
  record(event)


@snirid.on("WindowLayoutsChanged")
async def handle_layouts_changed(event):
  record(event)


@snirid.on("WindowClosed")
async def handle_window_closed(event):
  record(event)
""".strip() + "\n",
    encoding="utf-8",
  )

  monkeypatch.setattr(daemon_module, "NiriConnection", CacheStateFakeNiriConnection)

  async def exercise_daemon():
    run_task = asyncio.create_task(
      daemon.run(plugin_dirs=[tmp_path], socket_path="/fake/niri.sock")
    )

    plugin_module = await wait_for_plugin_module(daemon, "CALLS")
    event_names = [
      "WindowsChanged",
      "WindowOpenedOrChanged",
      "WindowFocusChanged",
      "WindowFocusTimestampChanged",
      "WindowUrgencyChanged",
      "WindowLayoutsChanged",
      "WindowClosed",
    ]

    for gate_index, event_name in enumerate(event_names):
      for _ in range(100):
        if event_name in plugin_module.CALLS:
          break
        await asyncio.sleep(0)
      assert event_name in plugin_module.CALLS
      for connection in CacheStateFakeNiriConnection.instances:
        connection.gates[gate_index].set()

    calls = plugin_module.CALLS

    initial = calls["WindowsChanged"]
    assert initial["focused_window_id"] == 41
    assert initial["windows"][41]["is_focused"] is True
    assert initial["windows"][42]["is_focused"] is False

    opened = calls["WindowOpenedOrChanged"]
    assert opened["windows"][41]["title"] == "updated-41"
    assert opened["windows"][41]["is_focused"] is True

    focus = calls["WindowFocusChanged"]
    assert focus["focused_window_id"] == 42
    assert focus["windows"][41]["is_focused"] is False
    assert focus["windows"][42]["is_focused"] is True

    timestamp = calls["WindowFocusTimestampChanged"]
    assert timestamp["windows"][42]["focus_timestamp"] == {
      "secs": 12,
      "nanos": 34,
    }

    urgency = calls["WindowUrgencyChanged"]
    assert urgency["windows"][42]["is_urgent"] is True

    layouts = calls["WindowLayoutsChanged"]
    assert layouts["windows"][41]["layout"] == {"tile_size": [800, 600]}
    assert layouts["windows"][42]["layout"] == {"tile_size": [900, 700]}

    closed = calls["WindowClosed"]
    assert 41 not in closed["windows"]
    assert closed["focused_window_id"] == 42

    daemon._stop_event.set()
    await run_task

  asyncio.run(exercise_daemon())

  assert len(CacheStateFakeNiriConnection.instances) == 2
  assert all(connection.closed for connection in CacheStateFakeNiriConnection.instances)
