<p align="center">
  <img src="docs/graphics/banner.svg" alt="Smoky Lavender GNOME" width="100%">
</p>

# Smoky Lavender • GNOME

**A cohesive, macOS-inspired GNOME desktop for Arch-based Linux.**

<p align="center">
  <img src="docs/graphics/restore-overview.svg" alt="301 packages selected for restoration, 2871 adapted icons, two adaptive themes" width="100%">
</p>

**GNOME 51 · Arch Linux / CachyOS · Wayland · x86-64**

> Your desktop, rebuilt from one repository. Restore the application inventory and exported visual configuration without copying private account data.

[Quick start](#installation) · [Features](#features) · [Wallpaper previews](#wallpaper-previews) · [Maintenance](#keep-your-snapshot-current) · [Recovery](#privacy-backups-and-redistribution)

## Features

| Component | Experience |
| --- | --- |
| Desktop | Coordinated Shell, dock, icons, cursors and extensions |
| Adaptive appearance | Automatic day/night switching and synchronized application colors |
| Terminal | Kitty-only terminal setup, adaptive Fastfetch artwork and Powerlevel10k |
| System apps | GTK3/GTK4 styling, calculator, text editor and software store |
| Media and productivity | Spotify, Chrome, Astra, VS Code and optional photo tools |
| System feedback | High-contrast volume, mute and brightness overlays |
| Portability | Local assets, installer checks and configuration backups |

## Wallpaper previews

These are the bundled wallpaper assets, not screenshots of a running desktop.

| Pearl Day | Midnight Lavender |
| :---: | :---: |
| <img src="assets/wallpapers/Lisa-Day.png" width="440" alt="Day wallpaper"> | <img src="assets/wallpapers/Lisa-Night.png" width="440" alt="Night wallpaper"> |

## Color system

| Role | Pearl Day | Midnight Lavender |
| --- | --- | --- |
| Background | `#F8F7FA` | `#25242A` |
| Foreground | `#383838` | `#EEEAF3` |
| Accent | `#625B74` | `#C7C2D9` |
| Schedule | 06:00–18:00 | 18:00–06:00 |

## Overview


Personal portable snapshot of Saksham's CachyOS desktop for Arch-based GNOME. Captured the actual themes, Lisa artwork, Kitty dashboard, dock, extensions and app appearance settings.

Tested source: GNOME Shell 51.2, GTK 3.24.52 / 4.24.2, x86-64. This is a customization installer, not an OS installer.

## Installation

### 01 — Before formatting

- Copy the entire repository to an external drive or a private remote that you can access after reinstalling.
- Back up personal files separately. This repository is not a disk image.
- Review the hardware-specific package list in `metadata/manual-system-packages.txt`.

### 02 — Prepare the new system

Install Arch Linux or CachyOS with GNOME and GDM. Log into the GNOME desktop as your normal user. Update the system using your distribution's supported procedure. Install a trusted AUR helper if you want AUR applications restored.

### 03 — Verify and restore

Open a terminal in the copied repository directory.

```bash
chmod +x install.sh
./install.sh --check
sha256sum -c metadata/SHA256SUMS --quiet
./install.sh --full
```

Review sudo, package-manager and AUR prompts. Allow time for downloads and optional builds. Log out and back in when finished.

### Choose your installation mode

| Command | What it does |
| --- | --- |
| `./install.sh --full` | Full package snapshot, themes, AUR apps, GDM and LightCraft |
| `./install.sh --snapshot` | Captured package inventory and desktop customization, without optional GDM/LightCraft |
| `./install.sh` | Core desktop customization and curated official packages |
| `./install.sh --no-packages` | Appearance only; prerequisites must already be installed |
| `./install.sh --aur` | Attempt curated optional packages |
| `./install.sh --gdm` | Include compatible login-screen customization |
| `./install.sh --lightcraft` | Include optional LightCraft build |
| `./install.sh --check` | Non-mutating payload and syntax validation |

### 04 — Confirm your desktop

```bash
gsettings get org.gnome.desktop.interface icon-theme
systemctl --user list-timers lavender-clock-theme.timer
systemctl --user status lavender-native-apps-sync.service
```

Expected icon theme: `Smoky-Lavender`. Review `~/.lavender-missing-packages.txt` if the installer reports unavailable packages. Reopen apps to load their new styling.

## Kitty-only terminal setup

GNOME uses Kitty by default, including XDG terminal selection. The existing Kitty configuration, Zsh and Fastfetch are retained. The captured package restoration lists exclude Alacritty, Foot, GNOME Console and Konsole. Full or snapshot installation offers dependency-checked removal of these four packages if already installed; pacman asks for confirmation. No forced removal is used. Dolphin may lose its optional Konsole integration.

Verify the configured default:

```bash
gsettings get org.gnome.desktop.default-applications.terminal exec
cat ~/.config/xdg-terminals.list
```

Expected: `'kitty'` and `kitty.desktop`.

## Keep your snapshot current

After installing or removing applications, run:

```bash
./scripts/capture-packages.sh
python3 scripts/refresh-checksums.py
./install.sh --check
sha256sum -c metadata/SHA256SUMS --quiet
git add metadata/
git commit -m "Refresh desktop package inventory"
```

This refreshes package lists, not arbitrary application preferences or personal files. Review the changes before committing. Back up the repository again after updates.

## Repository contents

| Folder | Contents |
| --- | --- |
| assets/wallpapers | Original Lisa Day/Night PNGs, terminal images |
| assets/themes | WhiteSur bases and Pearl/Midnight Shell and GTK3 variants |
| assets/icons | WhiteSur icon and Capitaine cursor archives |
| extensions | Dhruva, Just Perfection, User Themes and Lavender Apps |
| config/gnome | Allowlisted desktop, dock, extension and editor settings |
| config/gtk-4.0 | Native app palette, Files, Mission Center and system utility styling |
| config/kitty, config/fastfetch, config/zsh | Kitty split session, live dashboard, adaptive art and Powerlevel10k |
| config/systemd | Day/night timer and native-app watcher |
| config/vscode | Light/dark editor theme extension and selected settings |
| apps | Spotify, Astra, Chrome, GNOME Software, Calculator, Text Editor, PhotoCraft and LightCraft components |
| scripts | Portable installation and GNOME 51 GDM manager |
| metadata | Source versions, dependency lists, checksums, available licenses |

Pearl Day: 06:00–18:00, #F8F7FA / #383838 / #625B74. Midnight Lavender: 18:00–06:00, #25242A / #EEEAF3 / #C7C2D9.

```
systemctl --user list-timers lavender-clock-theme.timer
systemctl --user status lavender-native-apps-sync.service
```

## Compatibility and GDM

--full includes --gdm, --aur and --lightcraft. Login-screen customization requires GNOME Shell 51. On another major release, the installer skips custom Shell/extensions/GDM instead of changing unsupported resources. GTK4 styles are parsed before applying. The GDM manager rebuilds resources from the installed package, validates hashes, backs up the original, and does not restart a session. Restore the greeter from a TTY if needed:

```
sudo /usr/local/sbin/lavender-gdm restore
```

After a GNOME package upgrade, the manager refuses to apply old resources. Rebuild only on a compatible release.

## Optional apps and limitations

- Chrome: native Lavender color, system light/dark mode. If running, close Chrome then execute \~/.local/bin/lavender-chrome-theme. Existing theme extensions are not forcibly removed.
- VS Code: the local theme extension is copied, and appearance settings are merged. If existing settings are JSONC, merge config/vscode/appearance.json manually; no existing config is overwritten on parse failure.
- Spotify: local LavenderStudio day/night assets. Install Spotify and Spicetify, open and close Spotify once, then run spicetify backup apply --no-restart if needed. Package-specific permissions may need to be configured following Spicetify instructions. A failing Spotify hook does not block desktop day/night switching.
- Astra: expects the official AppImage at /opt/astra/astra.AppImage. Theme wraps a local extracted copy and falls back to original Astra if an update is unsupported. No vendor app binaries are bundled.
- LightCraft: --lightcraft rebuilds the captured upstream patch against pinned commit 0c35e24b330cff8b2e59485b25a9abedea497625. Internet, Rust build tools, significant disk space and time are required. Select Sync with System if needed. Original photo library is untouched.
- PhotoCraft: first install the application, open/close it, and re-run installation if needed. Saved interface theme selections depend on the app providing the smoky-lavender identifier; standalone palette source was not found.
- Calculator: user's compiled x86-64 Rust executable is captured with earlier Python source as fallback. Rust source was not found, so this component cannot be rebuilt from Rust source here.
- GNOME Software: rebuilds a native presentation-only overlay from the installed package. Incompatible app releases retain stock resources.
- Text Editor and Mission Center: syntax styles and Ctrl+Alt+Esc shortcut (unless there is a conflict).
- Powerlevel10k: generated prompt settings included; no original .zshrc copied or duplicate Fastfetch output added.

Optional packages are attempted individually using enabled repos or an existing paru/yay helper. The installer does not bootstrap an unreviewed AUR helper. If an optional app is unavailable, the saved theme remains in the repo for later use.

## Privacy, backups and redistribution

Local personal export, not a public distribution. Existing third-party WhiteSur GTK/icons, Capitaine cursor, GNOME extension assets and artwork are retained from the source device. Keep upstream notices and check the relevant redistribution rights before publishing. LightCraft notices are included where available.

No passwords, browser sessions, cookies, history, SSH keys, token files, full app preferences, media libraries, catalogs, package caches or full dconf database were exported. The old home path is replaced when installing. Artwork is copied from the configured desktop, so no wallpaper download is necessary.

Each installation backs up replaced files and selected prior dconf values under \~/.local/state/lavender-restore/\<timestamp\>/. Restore specific files from that directory if needed. GDM has separate system backups and its own restore command. To stop automatic theme switching:

```
systemctl --user disable --now lavender-clock-theme.timer lavender-native-apps-sync.service
```

The volume, mute and brightness OSD has explicit high-contrast icons, labels and level bars in both themes.

The packaged styles, script syntax, file links and archive extraction have been verified on the source PC. A complete fresh-system installation has not been tested. GNOME 51 is recommended.

## Smoky Lavender icon theme

The installer builds a separate WhiteSur-derived icon theme with muted lavender blue/purple accents across apps, folders, MIME types, devices and actions. Symbolic indicators and semantic warning colors are retained for accessibility. Uncovered icons fall back to the original theme and system defaults.

Rebuild: `python3 scripts/build-lavender-icons.py`

Activate: `gsettings set org.gnome.desktop.interface icon-theme Smoky-Lavender`

Restore: `gsettings set org.gnome.desktop.interface icon-theme WhiteSur`

Third-party icon artwork remains subject to upstream licensing.

Window controls use signature circular coral (close), pearl lavender (minimize), and smoky lavender (maximize/restore) styling for GTK3 and GTK4. Applications with custom decorations may retain their own controls.

## Full desktop package restoration

`./install.sh --full` restores the captured package inventory in addition to the existing themes and settings. Run from a fully updated Arch-based GNOME installation. Package installation may request sudo and AUR build confirmation. Packages unavailable in the enabled repositories or AUR are reported; install vendor-only applications from their original sources. Hardware-specific and OS packages are recorded in metadata/manual-system-packages.txt and deliberately not automatically installed. Current package versions are recorded for reference, not pinned.

Refresh the package inventory before a future reinstall with `./scripts/capture-packages.sh`. Then follow the maintenance instructions above to refresh checksums and commit the updated metadata. Personal files, credentials, browser profiles, untracked application binaries and arbitrary application settings are not captured.
