#!/usr/bin/env bash
set -euo pipefail
if [[ $(uname -s) != Linux ]]; then echo "Live installer requires Linux/Omarchy. On macOS use uv tool install . for video export." >&2; exit 1; fi
source_dir=$(cd "$(dirname "$0")/.." && pwd)
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}/pelagia"
bin="$HOME/.local/bin/pelagia"
missing=()
for pkg in gtk3 gtk-layer-shell python-gobject python-cairo python-pillow ttf-dejavu uv ffmpeg; do
    pacman -Q "$pkg" >/dev/null 2>&1 || missing+=("$pkg")
done
if (( ${#missing[@]} )); then printf 'Install dependencies first: sudo pacman -Syu --needed %s\n' "${missing[*]}"; exit 1; fi
if [[ -e "$bin" ]] && ! grep -q '^# Managed by Pelagia$' "$bin"; then echo "Refusing to overwrite existing $bin"; exit 1; fi
mkdir -p "$data_dir" "$(dirname "$bin")"
if [[ ! -d "$data_dir/venv" ]]; then uv venv --system-site-packages --python /usr/bin/python "$data_dir/venv"; fi
uv pip install --python "$data_dir/venv/bin/python" --no-deps --reinstall "$source_dir"
printf '#!/usr/bin/env bash\n# Managed by Pelagia\nexec %q -m pelagia "$@"\n' "$data_dir/venv/bin/python" > "$bin"
chmod +x "$bin"
"$bin" list
echo "Installed. Run $bin control start after logging into Hyprland."
