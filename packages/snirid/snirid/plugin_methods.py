from contextvars import Token
import importlib.util
import logging
from os import PathLike
from pathlib import Path
import sys
from types import ModuleType

from .daemon_base import SniriDaemonBase

logger = logging.getLogger('snirid.plugins')


class PluginMethods(SniriDaemonBase):
  @property
  def plugin_namespace(self):
    return self._plugin_namespace.get()

  def set_plugin_namespace(self, namespace: str):
    return self._plugin_namespace.set(namespace)

  def clear_plugin_namespace(self, token: Token[str]):
    self._plugin_namespace.reset(token)

  def _load_plugin_modules(self, plugin_dirs: list[str | PathLike[str]]):
    loaded: list[ModuleType] = []
    seen_dirs: set[Path] = set()

    for dir_index, plugin_dir in enumerate(plugin_dirs):
      dir_path = Path(plugin_dir).expanduser().resolve()
      dir_str = str(dir_path)

      if dir_path in seen_dirs:
        logger.info(f'Skipping loading plugins from duplicate directory: {dir_str}')
        continue
      seen_dirs.add(dir_path)

      if not dir_path.is_dir():
        raise FileNotFoundError(f"Plugin directory does not exist or not a directory: {dir_str}")

      added_to_path = False
      if dir_str not in sys.path:
        sys.path.insert(0, dir_str)
        added_to_path = True

      logger.info(f'Loading plugins from {dir_str!r}')
      try:
        paths = sorted(
          (
            path for path in dir_path.iterdir()
            if path.is_file() and path.suffix == ".py" and not path.name.startswith("_")
          ),
          key=lambda path: path.name,
        )

        for file_index, path in enumerate(paths):
          module_name = f"_snirid_plugin_{dir_index}_{file_index}_{path.stem}"
          spec = importlib.util.spec_from_file_location(module_name, path)
          if spec is None or spec.loader is None:
            raise ImportError(f"Cannot create an import specification for plugin: {path}")

          module = importlib.util.module_from_spec(spec)
          sys.modules[module_name] = module
          token = self.set_plugin_namespace(module_name)
          logger.info(f'Loading plugin {module_name!r} from {str(path)!r}')
          try:
            spec.loader.exec_module(module)
          except Exception as exc:
            raise ImportError(f"Failed to load plugin from {str(path)!r}") from exc
          finally:
            self.clear_plugin_namespace(token)

          loaded.append(module)
      finally:
        if added_to_path:
          try:
            sys.path.remove(dir_str)
          except ValueError:
            pass

    return loaded
