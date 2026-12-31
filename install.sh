#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")"
ROOT="$PWD"
if (( EUID == 0 )); then echo "Run as your normal desktop user, not root."; exit 1; fi
packages=1; aur=0; gdm=0; lightcraft=0; check=0; snapshot=0
for x in "$@"; do
  case "$x" in
    --full) aur=1; gdm=1; lightcraft=1; snapshot=1 ;;
    --snapshot) snapshot=1 ;;
    --no-packages) packages=0 ;;
    --aur) aur=1 ;;
    --gdm) gdm=1 ;;
    --lightcraft) lightcraft=1 ;;
    --check|--dry-run) check=1; packages=0 ;;
    --help|-h) echo 'Usage: ./install.sh [--full] [--snapshot] [--no-packages] [--aur] [--gdm] [--lightcraft] [--check]'; exit 0 ;;
    *) echo "Unknown option: $x"; exit 2 ;;
  esac
done
if (( check )); then exec python3 scripts/install.py --check; fi
command -v pacman >/dev/null || { echo 'Arch Linux required.'; exit 1; }
if [[ ! "${XDG_CURRENT_DESKTOP:-}" =~ GNOME ]] || [[ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ]]; then
  echo "Log into GNOME and run this from its terminal."; exit 1
fi
if (( packages )); then
  official=()
  while IFS= read -r p; do
    [[ -z "$p" || "$p" == \#* ]] && continue
    if pacman -Si "$p" >/dev/null 2>&1; then official+=("$p"); else echo "Unavailable in enabled repos: $p"; fi
  done < metadata/official-packages.txt
  if (("${#official[@]}")); then sudo pacman -S --needed "${official[@]}"; fi
fi
if (( snapshot && packages )); then bash "$ROOT/scripts/restore-packages.sh"; fi
if (( aur && packages )); then
  group=()
  while IFS= read -r p; do
    [[ -z "$p" || "$p" == \#* ]] && continue
    pacman -Q "$p" >/dev/null 2>&1 || group+=("$p")
  done < metadata/optional-packages.txt
  if (("${#group[@]}")); then
    helper=""
    if command -v paru >/dev/null; then helper=paru; elif command -v yay >/dev/null; then helper=yay; fi
    for p in "${group[@]}"; do
      if pacman -Si "$p" >/dev/null 2>&1; then
        sudo pacman -S --needed "$p" || echo "Skipped $p"
      elif [[ -n "$helper" ]]; then
        "$helper" -S --needed "$p" || echo "Optional package $p unavailable or declined."
      else echo "Install optional $p with your preferred AUR helper."; fi
    done
  fi
fi
python3 "$ROOT/scripts/install.py"
# Full restoration also offers to remove the superseded terminal emulators.
if (( snapshot && packages )); then
  bash "$ROOT/scripts/kitty-only.sh"
fi
if (( lightcraft )); then bash "$ROOT/scripts/build-lightcraft.sh" || echo 'LightCraft build skipped/failed; original unchanged.'; fi
if (( gdm )); then bash "$ROOT/scripts/install-gdm.sh" || echo 'GDM customization skipped/stopped safely; see README.'; fi
echo 'Done. Save work and log out/in. Backup: ~/.local/state/lavender-restore/'
