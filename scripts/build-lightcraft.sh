#!/usr/bin/env bash
# Rebuild only the pinned open-source LightCraft theme customization.
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")/.."
ROOT="$PWD"
BASE="$HOME/.local/share/lightcraft-lavender"
COMMIT=0c35e24b330cff8b2e59485b25a9abedea497625
SRC="$BASE/source-$COMMIT"
mkdir -p "$BASE"
if ! command -v cargo >/dev/null; then
  sudo pacman -S --needed rust base-devel clang cmake pkgconf
fi
if [[ ! -d "$SRC/.git" ]]; then
  git clone --filter=blob:none --no-checkout https://github.com/storytold/lightcraft.git "$SRC"
  git -C "$SRC" checkout --detach "$COMMIT"
fi
[[ "$(git -C "$SRC" rev-parse HEAD)" == "$COMMIT" ]] || { echo 'Unexpected LightCraft source revision.'; exit 1; }
if git -C "$SRC" apply --check "$ROOT/apps/lightcraft/smoky-lavender.patch"; then
  git -C "$SRC" apply "$ROOT/apps/lightcraft/smoky-lavender.patch"
elif git -C "$SRC" apply --reverse --check "$ROOT/apps/lightcraft/smoky-lavender.patch"; then
  echo 'LightCraft palette patch already applied.'
else echo 'Source differs from the verified patch; stopped.'; exit 1; fi
echo 'Building LightCraft (this may take considerable time and disk space).'
CARGO_TARGET_DIR="$BASE/target" cargo build --manifest-path "$SRC/Cargo.toml" --locked --release -p lightcraft
mkdir -p "$BASE/bin" "$BASE/config" "$BASE/library" "$HOME/.local/bin" "$HOME/.local/share/applications"
if [[ -f "$BASE/bin/lightcraft" ]]; then cp -p "$BASE/bin/lightcraft" "$BASE/bin/lightcraft.backup-$(date +%s)"; fi
install -m 0755 "$BASE/target/release/lightcraft" "$BASE/bin/lightcraft"
python3 - "$ROOT" <<'PY'
from pathlib import Path
import sys
root=Path(sys.argv[1]);home=Path.home()
for n,d,m in [('lightcraft-lavender',home/'.local/bin/lightcraft-lavender',0o755),('lightcraft-lavender.desktop',home/'.local/share/applications/lightcraft-lavender.desktop',0o644)]:
 if d.exists():d.with_name(d.name+'.pre-lavender').write_bytes(d.read_bytes())
 d.write_text((root/'apps/lightcraft'/n).read_text().replace('@HOME@',str(home)));d.chmod(m)
PY
echo 'LightCraft Lavender installed in its own configuration and library directory.'
