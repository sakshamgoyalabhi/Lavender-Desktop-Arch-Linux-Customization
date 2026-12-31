# Smoky Lavender • GNOME

Personal portable snapshot of Saksham's CachyOS desktop for Arch-based GNOME. Captured the actual themes, Lisa artwork, Kitty dashboard, dock, extensions and app appearance settings.

Tested source: GNOME Shell 51.2, GTK 3.24.52 / 4.24.2, x86-64. This is a customization installer, not an OS installer.

## Reinstall in one command

1. Keep this repository or its export on a drive you will not erase.
2. Install Arch/CachyOS, GNOME and GDM. Log into GNOME and update the system normally.
3. Open a terminal in the extracted repository:

~~~sh
chmod +x install.sh
./install.sh --full
~~~

Review package-manager, AUR and administrator prompts. Save your work and log out/in or reboot when finished.

The default ./install.sh applies the user-level desktop and application themes and available official packages without modifying GDM. Use ./install.sh --no-packages if prerequisites are installed. Run ./install.sh --check for a non-mutating sanity check, or bash scripts/verify.sh to verify checksums.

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

Pearl Day: 06:00–18:00, #F8F7FA / #383838 / #625B74.
Midnight Lavender: 18:00–06:00, #25242A / #EEEAF3 / #C7C2D9.

~~~sh
systemctl --user list-timers lavender-clock-theme.timer
systemctl --user status lavender-native-apps-sync.service
~~~

## Compatibility and GDM

--full includes --gdm, --aur and --lightcraft. Login-screen customization requires GNOME Shell 51. On another major release, the installer skips custom Shell/extensions/GDM instead of changing unsupported resources. GTK4 styles are parsed before applying. The GDM manager rebuilds resources from the installed package, validates hashes, backs up the original, and does not restart a session. Restore the greeter from a TTY if needed:

~~~sh
sudo /usr/local/sbin/lavender-gdm restore
~~~

After a GNOME package upgrade, the manager refuses to apply old resources. Rebuild only on a compatible release.

## Optional apps and limitations

- Chrome: native Lavender color, system light/dark mode. If running, close Chrome then execute ~/.local/bin/lavender-chrome-theme. Existing theme extensions are not forcibly removed.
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

Each installation backs up replaced files and selected prior dconf values under ~/.local/state/lavender-restore/<timestamp>/. Restore specific files from that directory if needed. GDM has separate system backups and its own restore command. To stop automatic theme switching:

~~~sh
systemctl --user disable --now lavender-clock-theme.timer lavender-native-apps-sync.service
~~~

The volume, mute and brightness OSD has explicit high-contrast icons, labels and level bars in both themes.

The packaged styles, script syntax, file links and archive extraction have been verified on the source PC. A complete fresh-system installation has not been tested. GNOME 51 is recommended.
