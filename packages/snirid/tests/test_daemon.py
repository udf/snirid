import asyncio

from snirid import SniriDaemon
import snirid.daemon as daemon_module

from .test_helpers import (
  reassign_daemon_instance,
  wait_for_call_count,
  wait_for_plugin_module,
)


class FakeNiriConnection:
  instances: list["FakeNiriConnection"] = []

  def __init__(self, socket_path):
    self.socket_path = socket_path
    self.closed = False
    self.instances.append(self)

  async def open(self):
    return self

  async def close(self):
    self.closed = True

  async def iter_event_stream(self):
    yield {"TestEvent": {"answer": 42}}
    await asyncio.Event().wait()


def test_load_plugin_from_directory(tmp_path):
  plugin = tmp_path / "example_plugin.py"
  plugin.write_text("LOADED = True\n", encoding="utf-8")

  daemon = SniriDaemon()
  loaded = daemon._load_plugin_modules([tmp_path])

  assert len(loaded) == 1
  assert loaded[0].LOADED is True


def test_event_handler_is_called_for_fake_event(tmp_path, monkeypatch):
  daemon = reassign_daemon_instance(monkeypatch)
  FakeNiriConnection.instances = []

  plugin = tmp_path / "event_plugin.py"
  plugin.write_text(
    """
from snirid import snirid

CALLS = []

@snirid.on("TestEvent")
async def handle_test_event(event):
  CALLS.append(event)
""".strip() + "\n",
    encoding="utf-8",
  )

  monkeypatch.setattr(daemon_module, "NiriConnection", FakeNiriConnection)

  async def exercise_daemon():
    run_task = asyncio.create_task(
      daemon.run(plugin_dirs=[tmp_path], socket_path="/fake/niri.sock")
    )

    plugin_module = await wait_for_plugin_module(daemon, "CALLS")
    await wait_for_call_count(plugin_module, 1)

    assert len(plugin_module.CALLS) == 1
    event = plugin_module.CALLS[0]
    assert event.name == "TestEvent"
    assert event.data == {"answer": 42}
    assert event.daemon is daemon

    daemon._stop_event.set()
    await run_task

  asyncio.run(exercise_daemon())

  assert len(FakeNiriConnection.instances) == 2
  assert all(connection.closed for connection in FakeNiriConnection.instances)
