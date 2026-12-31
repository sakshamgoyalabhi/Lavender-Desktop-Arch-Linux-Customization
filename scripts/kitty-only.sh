#!/usr/bin/env bash
set -euo pipefail
# Keep Kitty, its terminfo, shell integration, and all shells.
if ! command -v kitty >/dev/null || ! pacman -Q kitty >/dev/null 2>&1; then
  echo "Kitty is not installed; retaining all existing terminals."
  exit 0
fi
targets=()
for p in alacritty foot gnome-console konsole; do
  if pacman -Q "$p" >/dev/null 2>&1; then targets+=("$p"); fi
done
if (( ${#targets[@]} )); then
  echo "Removing superseded terminals (review pacman's confirmation)."
  # No cascade, forced removal, or dependency bypass.
  if ! sudo pacman -R "${targets[@]}"; then
    echo "Other terminals retained: removal was declined or package dependencies prevented it."
  fi
fi
