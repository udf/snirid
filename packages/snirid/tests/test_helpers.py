import asyncio

import snirid
from snirid import SniriDaemon
import snirid.instance as instance_module


def reassign_daemon_instance(monkeypatch):
  daemon = SniriDaemon()
  monkeypatch.setattr(snirid, "snirid", daemon)
  monkeypatch.setattr(instance_module, "snirid", daemon)
  return daemon


async def wait_for_plugin_module(daemon, attribute):
  for _ in range(100):
    plugin_module = next(
      (module for module in daemon._plugin_modules if hasattr(module, attribute)),
      None,
    )
    if plugin_module is not None:
      return plugin_module
    await asyncio.sleep(0)
  raise AssertionError(f"No loaded plugin module has attribute {attribute!r}")


async def wait_for_call_count(plugin_module, count):
  for _ in range(100):
    if len(plugin_module.CALLS) >= count:
      return
    await asyncio.sleep(0)
  raise AssertionError(f"Expected at least {count} calls, found {len(plugin_module.CALLS)}")


async def wait_for_queue_item(queue, timeout=1):
  return await asyncio.wait_for(queue.get(), timeout=timeout)
