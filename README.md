# PELAGIA
A living ASCII wallpaper engine.

**Habitat 01:** an emerald cyberpunk aquarium. A luminous jellyfish drifts and turns through the tank while fish swim, compete for food, and navigate plants, stones and rising bubbles. This is a real procedural simulation, not a repeating video.

[![Habitat 01, cyberpunk palette](preview.png)](https://github.com/antonvice/pelagia/releases)

[Watch the animated wallpaper and code reel](https://github.com/antonvice/pelagia/releases).

## Install on Omarchy / Hyprland

```sh
git clone https://github.com/antonvice/pelagia.git
cd pelagia
./scripts/install-omarchy.sh
~/.local/bin/pelagia control start
```

The installer checks Arch packages and installs in a user-local virtual environment. It does not change your wallpaper settings or compositor configuration. If dependencies are missing, follow the printed pacman command. In a Wayland session, Pelagia uses GTK layer-shell on the bottom layer, beneath ordinary windows, without taking input. The existing wallpaper remains as a fallback when stopped. Rendering targets 60 Hz translation and 30 Hz simulation geometry (best effort); actual performance depends on hardware. A 1280-pixel internal canvas is scaled to the monitor.

Optional Omarchy shell bar widget (requires the Omarchy plugin system):

```sh
omarchy plugin add https://github.com/antonvice/pelagia.git
omarchy plugin enable antonvice.pelagia
```

Add the widget to your bar if it isn't automatically visible. Left-click toggles the wallpaper; right-click cycles themes. The bar plugin controls the separately installed renderer. It does not replace Omarchy's wallpaper compositor or require modifying OWE. To launch on login, add the following to your existing Hyprland autostart configuration:

```ini
exec-once = ~/.local/bin/pelagia control start
```

```sh
pelagia list
pelagia control status
pelagia control select --scene aquarium --theme amber
pelagia control stop
pelagia run --scene aquarium --theme cyberpunk --render-width 1920 --fps 60 --body-fps 30 --no-hud
```

Stop a managed renderer before launching a manual instance. For an OLED display, keep normal display sleep and panel maintenance enabled. Use `--no-hud` for a less static visual.

## Remove from Omarchy / Hyprland

Stop the renderer first. If you added the optional autostart line above, remove that line from your own Hyprland config, then remove the optional bar plugin:

```sh
~/.local/bin/pelagia control stop
omarchy plugin remove antonvice.pelagia
```

The plugin removal command asks for confirmation. Skip it if you never installed the widget. To remove the renderer installed by this repository, verify the managed launcher marker, then remove the user-local launcher and its dedicated virtual environment:

```sh
if grep -qx '# Managed by Pelagia' "$HOME/.local/bin/pelagia"; then
  rm -- "$HOME/.local/bin/pelagia"
  rm -rf -- "${XDG_DATA_HOME:-$HOME/.local/share}/pelagia/venv"
fi
```

This leaves your preferences in `${XDG_CONFIG_HOME:-$HOME/.config}/pelagia/settings.json` and leaves your previous wallpaper and other plugins intact. If you installed with `uv tool install .` instead, use `uv tool uninstall pelagia-wallpaper`.

## Export videos and stills (macOS/Linux)

Install FFmpeg separately, then use Python 3.10+ (or uv):

```sh
uv tool install .
pelagia still --start 3 --width 1920 --height 1080 -o aquarium.png
pelagia render --seconds 20 --width 1920 --height 1080 --fps 30 -o aquarium.mp4
pelagia render --seconds 20 --width 720 --height 1280 --code-panel --code-theme emerald -o aquarium-reel.mp4
```

Scene themes: **cyberpunk**, **abyss**, **amber**. Code panel themes: **emerald**, **graphite**, **violet**. The optional code panel uses the installed scene's actual source with smoothly scrolling lines and transitions between files. MP4 exports are silent H.264. Use `--seed`, `--fish-count`, `--feed-interval`, `--speed` and `--start` to control the simulation. A finite exported video is not guaranteed seamless; for a continuous wallpaper, use the live renderer. For a non-procedural fallback, choose an exported video with Omarchy's wallpaper selector.

## Add a habitat

The simulation/scene and output backends are independent. A new scene factory accepts `SceneConfig` and implements:

- `name`: unique scene name
- `prepare(t, width, height) -> Frame`: background and independent sprite layers
- `offset(key, t, width, height) -> (dx, dy)`: smooth motion between geometry updates
- `sources() -> tuple[Path, ...]`: source files for the optional code reel

Register an installed Python package's factory under an entry point:

```toml
[project.entry-points."pelagia.scenes"]
city = "my_city.scene:CityScene"
```

The engine discovers installed entry points, so the same CLI and live renderer support new habitats. Only install trusted packages: plugins execute Python. Themes are independent palettes in `themes.py`; aquarium logic is in `aquarium.py`, the jellyfish renderer in `jellyfish.py`, and compositing in `engine.py`.

## Development
```sh
uv run --with pytest pytest -q
uv build
```

V0.1: Aquarium simulation, three palettes, GTK/Wayland live renderer, Omarchy bar widget and cross-platform MP4/PNG exporter. The simulation and exports are testable on macOS; live Wayland integration requires testing on the target Linux machine.

MIT licensed.
