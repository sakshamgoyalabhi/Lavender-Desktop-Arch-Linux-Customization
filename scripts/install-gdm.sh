#!/usr/bin/env bash
# Only apply the login greeter on the tested GNOME Shell major version.
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")/.."
if ! gnome-shell --version | grep -Eq '(^| )51\.'; then echo 'GDM theme requires GNOME Shell 51; skipped.'; exit 0; fi
command -v gresource >/dev/null && command -v glib-compile-resources >/dev/null || { echo 'Install glib2-devel first.'; exit 1; }
if ! pacman -Q gdm >/dev/null 2>&1; then echo 'GDM is not installed; skipped.'; exit 0; fi
echo 'GDM changes system greeter resources. Original resource is backed up by the manager.'
echo 'No running GNOME session will be restarted. Review sudo prompt.'
sudo install -d -m 0755 /usr/local/share/lavender-gdm
sudo install -m 0644 assets/wallpapers/Lisa-Day.png assets/wallpapers/Lisa-Night.png /usr/local/share/lavender-gdm/
sudo python3 scripts/lavender-gdm.py install --day-image "$PWD/assets/wallpapers/Lisa-Day.png" --night-image "$PWD/assets/wallpapers/Lisa-Night.png"
sudo /usr/local/sbin/lavender-gdm panel
sudo /usr/local/sbin/lavender-gdm quick-settings
sudo /usr/local/sbin/lavender-gdm calendar
sudo /usr/local/sbin/lavender-gdm enable-auto
echo 'GDM applied. To restore: sudo /usr/local/sbin/lavender-gdm restore'
