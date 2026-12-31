#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/.."
mkdir -p metadata
pacman -Qqen | sort -u > metadata/current-native-packages.txt
pacman -Qqem | sort -u > metadata/current-foreign-packages.txt
pacman -Q | sort > metadata/current-package-versions.txt
# Exclude OS-specific and hardware-sensitive packages from automatic restoration.
pattern='^(linux($|-)|nvidia($|-)|lib32-nvidia|cachyos-|grub($|-)|efibootmgr$|mkinitcpio($|-)|dracut($|-)|systemd($|-)|intel-ucode$|amd-ucode$|intel-lpmd$|base$|base-devel$|pacman($|-)|archlinux-keyring$|amdvlk$|xf86-video-|cnijfilter|scangear)'
grep -E "$pattern" metadata/current-native-packages.txt > metadata/manual-system-packages.txt || :
grep -E "$pattern" metadata/current-foreign-packages.txt >> metadata/manual-system-packages.txt || :
grep -Ev "$pattern" metadata/current-native-packages.txt > metadata/restore-native-packages.txt || :
grep -Ev "$pattern" metadata/current-foreign-packages.txt > metadata/restore-foreign-packages.txt || :
# Do not reinstall the four terminal emulators replaced by Kitty.
for f in metadata/restore-native-packages.txt metadata/restore-foreign-packages.txt; do
 sed -i -E '/^(alacritty|foot|gnome-console|konsole)$/d' "$f"
done
if command -v flatpak >/dev/null; then
 flatpak list --app --columns=application,origin | sort -u > metadata/current-flatpaks.tsv
else : > metadata/current-flatpaks.tsv; fi
echo 'Package inventory captured. Review and commit metadata changes.'
