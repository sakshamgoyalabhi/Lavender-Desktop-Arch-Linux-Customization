#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/.."
missing=()
native=()
foreign=()
while IFS= read -r p; do
 [[ -z "$p" ]] && continue
 if pacman -Q "$p" >/dev/null 2>&1; then continue; fi
 if pacman -Si "$p" >/dev/null 2>&1; then native+=("$p"); else foreign+=("$p"); fi
done < <(sort -u metadata/restore-native-packages.txt metadata/restore-foreign-packages.txt)
if (( ${#native[@]} )); then
 sudo pacman -S --needed "${native[@]}" || { echo 'Native package transaction failed; resolve before continuing.'; exit 1; }
fi
helper=''
if command -v paru >/dev/null; then helper=paru; elif command -v yay >/dev/null; then helper=yay; fi
for p in "${foreign[@]}"; do
 if [[ -n "$helper" ]]; then "$helper" -S --needed "$p" || missing+=("$p"); else missing+=("$p"); fi
done
while IFS=$'\t' read -r app origin; do
 [[ -z "$app" ]] && continue
 if command -v flatpak >/dev/null && [[ -n "$origin" ]] && flatpak remotes --columns=name | grep -Fxq "$origin"; then
  flatpak install --user "$origin" "$app" || missing+=("$app")
 else missing+=("$app"); fi
done < metadata/current-flatpaks.tsv
if (( ${#missing[@]} )); then
 printf 'Not restored (missing source, helper or declined): %s\n' "${missing[@]}"
 printf '%s\n' "${missing[@]}" > "$HOME/.lavender-missing-packages.txt"
fi
