# snirid - Sam's Niri Daemon

Snirid is a plugin-based daemon that connects to the Niri Wayland compositor through its IPC socket. It receives Niri events, maintains a window cache, and dispatches events to Python plugins.

## Running

Enter the development shell:

```sh
nix develop
```

Start snirid:

```sh
snirid --plugin-dirs /path/to/plugins
```

You can also run the module directly:

```sh
python -m snirid --plugin-dirs /path/to/plugins
```

Add `--help` to see all available opions:

```sh
snirid --help
```

## Home Manager

Add the flake to your inputs:

```nix
{
  # ...
  inputs = {
    # ...
    snirid = {
      url = "github:udf/snirid";
      inputs.nixpkgs.follows = "nixpkgs"; # optional
    };
    # ...
  };
  # ...
}
```

Import the module and enable the service:

```nix
{
  imports = [ inputs.snirid.homeModules.snirid ];

  services.snirid = {
    enable = true;
    pluginDirs = [ ./plugins ];
    extraArgs = [ "--log-level" "DEBUG" ];
  };
}
```

The Home Manager module starts snirid as a systemd user service. It requires `WAYLAND_DISPLAY` and `NIRI_SOCKET` to be present.

See `modules/home-manager.nix` for all the options.

## Plugins

Plugins are standalone Python files in a configured plugin directory. Import the singleton `snirid` instance and register async handlers with `@snirid.on(...)`.

```python
from snirid import snirid

@snirid.on("WindowOpenedOrChanged")
async def handle_window(event):
    window = event.data["window"]
    print(window["id"], window["title"])
```

This will match every event like `{"WindowOpenedOrChanged": data}` and call your handler with `data` in `event.data` and `WindowOpenedOrChanged` in `event.name`.

To send a Niri command from a handler:

```python
await event.command({
    "Action": {
        "MoveWindowToFloating": {
            "id": 42,
        }
    }
})
```

`event.command` sends a JSON payload to Niri and returns the decoded response. `sniri.command` can be used if outside a handler.

### Window update events

Use `WindowUpdateEvent` to receive every initial or changed window state from the cache:

```python
from snirid import snirid, WindowUpdateEvent

@snirid.on(WindowUpdateEvent)
async def handle_window_update(event):
    match event.data:
        case {"app_id": "mpv", "id": window_id} if not event.tags.get("seen", False):
            event.tags["seen"] = True

            await event.command({
                "Action": {
                    "MoveWindowToFloating": {
                        "id": window_id,
                    }
                }
            })
```

`event.data` contains the window object for window update events. The `tags` field is a persistent dictionary that belongs to the current plugin and lasts while the window remains cached. You can use it to remember actions your plugin has already taken for a window, such as applying a custom window rule only once.

The daemon also exposes methods for inspecting cached windows:

```python
# gets the whole CachedWindow object (if available) which contains the tags for every plugin
cached = snirid.get_cached_window(window_id)
# to get the tags for this plugin:
plugin_tags = snirid.get_cached_window_tags(window_id)
```

## Development

Run inside the Nix development shell:

```sh
nix develop
# do whatever...

# then run tests:
pytest
```

## License

MIT License. See `packages/snirid/default.nix` for package metadata.
