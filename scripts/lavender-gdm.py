#!/usr/bin/python3
"""Smoky Lavender GDM theme manager for CachyOS / Arch GNOME 51 (desktop panel, Quick Settings and high-contrast calendar synchronization).
Run as root on the target PC. No Python packages are required.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import pwd
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

LIVE = Path('/usr/share/gnome-shell/gnome-shell-theme.gresource')
STATE = Path('/var/lib/lavender-gdm')
COMMAND = Path('/usr/local/sbin/lavender-gdm')
UNITS = Path('/etc/systemd/system')
UNIT = 'lavender-gdm-theme'
PACMAN_LOCK = Path('/var/lib/pacman/db.lck')
MARKER = '/* LAVENDER-GDM managed customization */'
IMAGE_NAME = 'lavender-gdm-wallpaper.png'
DAY = Path('/usr/local/share/lavender-gdm/Lisa-Day.png')
NIGHT = DAY.with_name('Lisa-Night.png')
CSS_NAMES = {'gnome-shell.css', 'gnome-shell-light.css', 'gnome-shell-dark.css'}

def run(*cmd):
    result = subprocess.run([str(x) for x in cmd], check=False, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"{cmd[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout

def digest(data):
    return hashlib.sha256(data).hexdigest()

def file_hash(path):
    return digest(path.read_bytes())

def version():
    parts = run('/usr/bin/pacman', '-Q', 'gnome-shell').decode().split()
    if len(parts) != 2 or parts[0] != 'gnome-shell' or not re.fullmatch(r'[0-9A-Za-z:._+~-]+', parts[1]):
        raise RuntimeError('Cannot determine the installed GNOME Shell package version.')
    return parts[1]

def names(bundle):
    result = run('/usr/bin/gresource', 'list', bundle).decode().splitlines()
    if not result or len(set(result)) != len(result):
        raise RuntimeError('The resource list is empty or contains duplicate paths.')
    for name in result:
        if not name.startswith('/') or name.startswith('//') or name.endswith('/') or '..' in PurePosixPath(name).parts:
            raise RuntimeError(f'Unexpected resource name: {name!r}')
        if str(PurePosixPath(name)) != name:
            raise RuntimeError(f'Noncanonical resource name: {name!r}')
    return result

def extract(bundle, name):
    return run('/usr/bin/gresource', 'extract', bundle, name)

def css_overlay(mode, image_resource):
    # A restrained paper/glass effect without unsupported CSS blur or
    # modifying the native GDM actor tree. All authentication remains native.
    if mode == 'day':
        p = dict(bg='#EEEAF3', ink='#25242A', muted='#494353',
                 surface='rgba(248,245,251,0.97)', hover='rgba(235,230,243,0.99)',
                 entry='#FFFFFF', edge='#B7AEC8', focus='#665579',
                 accent='#706685', selection='#655579', selected='#FFFFFF',
                 avatar='#514A61', avatar_ink='#F8F5FC', shadow='rgba(28,22,44,0.26)',
                 panel='rgba(37,36,42,0.88)', warning='#8C2545',
                 action='#55486B', action_ink='#FFFFFF')
    else:
        p = dict(bg='#25242A', ink='#EEEAF3', muted='#C7C2D9',
                 surface='rgba(37,36,47,0.96)', hover='rgba(59,54,73,0.98)',
                 entry='#302D3B', edge='#655F76', focus='#C7C2D9',
                 accent='#C7C2D9', selection='#C7C2D9', selected='#25242A',
                 avatar='#4F485F', avatar_ink='#EEEAF3', shadow='rgba(6,4,12,0.48)',
                 panel='rgba(29,27,39,0.90)', warning='#FFB5C6',
                 action='#C7C2D9', action_ink='#25242A')
    # The account name gets reliable contrast, but labels nested inside
    # account cards remain transparent to avoid multiple boxed rectangles.
    return f"""
{MARKER}
#lockDialogGroup {{
    background-color: {p['bg']};
    background-image: url("resource://{image_resource}");
    background-size: cover;
    background-position: center;
}}
.login-dialog {{
    background-color: transparent;
    background-image: none;
    color: {p['ink']};
}}
.login-dialog .login-dialog-user-list-item,
.login-dialog .login-dialog-user-list:expanded .login-dialog-user-list-item {{
    color: {p['ink']};
    background-color: {p['surface']};
    border: 1px solid {p['edge']};
    border-radius: 26px;
    box-shadow: 0 6px 22px {p['shadow']};
}}
.login-dialog .login-dialog-user-list-item:hover,
.login-dialog .login-dialog-user-list-item:focus,
.login-dialog .login-dialog-user-list-item:selected,
.login-dialog .login-dialog-user-list:expanded .login-dialog-user-list-item:selected {{
    color: {p['ink']};
    background-color: {p['hover']};
    border-color: {p['focus']};
    box-shadow: 0 6px 22px {p['shadow']};
}}
.login-dialog .user-widget {{
    color: {p['ink']};
    background-color: transparent;
}}
.login-dialog .login-dialog-username,
.login-dialog .user-widget-label {{
    color: {p['ink']} !important;
    background-color: {p['surface']};
    font-weight: bold;
    border: 1px solid {p['edge']};
    border-radius: 18px;
    padding: 7px 16px;
}}
.login-dialog .login-dialog-user-list-item StLabel,
.login-dialog .login-dialog-user-list-item .user-widget-label,
.login-dialog .login-dialog-user-list-item:selected StLabel,
.login-dialog .login-dialog-user-list-item:focus StLabel {{
    color: {p['ink']} !important;
    background-color: transparent;
    border: none;
    border-radius: 0;
    font-weight: bold;
}}
.login-dialog .user-icon,
.login-dialog .login-dialog-user-list-item .user-icon,
.login-dialog .user-widget .user-icon,
.login-dialog .login-dialog-user-list-item-icon {{
    color: {p['avatar_ink']} !important;
    background-color: {p['avatar']};
    border: 1px solid #C7C2D9;
    border-radius: 999px;
    box-shadow: 0 3px 10px {p['shadow']};
}}
.login-dialog .login-dialog-user-list-item StIcon,
.login-dialog .user-widget StIcon {{
    color: {p['ink']} !important;
}}
.login-dialog .user-icon StIcon,
.login-dialog .user-widget .user-icon StIcon,
.login-dialog .login-dialog-user-list-item .user-icon StIcon,
.login-dialog .login-dialog-user-list-item-icon StIcon,
.login-dialog .user-widget StIcon.user-icon {{
    color: {p['avatar_ink']} !important;
}}
.login-dialog .login-dialog-prompt-layout {{
    background-color: {p['surface']};
    border: 1px solid {p['edge']};
    border-radius: 24px;
    box-shadow: 0 6px 25px {p['shadow']};
    padding: 16px 18px;
}}
.login-dialog .login-dialog-prompt-label {{
    color: {p['ink']} !important;
    font-weight: bold;
    background-color: {p['surface']};
    border-radius: 10px;
}}
.login-dialog .login-dialog-prompt-layout .login-dialog-prompt-label,
.login-dialog .login-dialog-prompt-layout StLabel {{
    color: {p['ink']};
    background-color: transparent;
}}
.login-dialog .login-dialog-prompt-layout .login-dialog-message-warning {{
    color: {p['warning']} !important;
}}
.login-dialog StEntry {{
    color: {p['ink']};
    background-color: {p['entry']};
    border: 1px solid {p['edge']};
    border-radius: 18px;
    selection-background-color: {p['selection']};
    selected-color: {p['selected']};
}}
.login-dialog StEntry:focus {{
    border-color: {p['focus']};
    box-shadow: 0 0 0 2px {p['focus']};
}}
.login-dialog StEntry StIcon {{
    color: {p['ink']} !important;
}}
.login-dialog .login-dialog-not-listed-button,
.login-dialog .login-dialog-session-list-button {{
    color: {p['avatar_ink']};
    background-color: {p['avatar']};
    border: 1px solid {p['edge']};
    border-radius: 18px;
}}
.login-dialog .login-dialog-not-listed-button StLabel,
.login-dialog .login-dialog-session-list-button StIcon {{
    color: {p['avatar_ink']} !important;
}}
.login-dialog .modal-dialog-button {{
    color: {p['ink']};
    background-color: {p['surface']};
    border-radius: 16px;
    border: 1px solid {p['edge']};
}}
.login-dialog .modal-dialog-button:hover,
.login-dialog .modal-dialog-button:focus {{
    color: {p['ink']};
    background-color: {p['hover']};
    border-color: {p['focus']};
}}
.login-dialog .modal-dialog-button:default {{
    background-color: {p['action']};
    color: {p['action_ink']};
    border-color: {p['focus']};
}}
.login-dialog .modal-dialog-button:default StLabel,
.login-dialog .modal-dialog-button:default StIcon {{
    color: {p['action_ink']} !important;
}}
#panel.login-screen {{
    background-color: {p['panel']};
    color: #EEEAF3;
}}
#panel.login-screen .panel-button,
#panel.login-screen .panel-button StIcon,
#panel.login-screen .panel-button StLabel,
#panel.login-screen .system-status-icon {{
    color: #EEEAF3 !important;
}}
"""

def build_variants(original, day_image, night_image, directory):
    originals = {name: extract(original, name) for name in names(original)}
    css_paths = [name for name in originals if PurePosixPath(name).name in CSS_NAMES]
    if not css_paths:
        raise RuntimeError('No known normal GNOME Shell stylesheet was found; original left untouched.')
    decoded = {name: originals[name].decode('utf-8') for name in css_paths}
    if not any('#lockDialogGroup' in value and '.login-dialog' in value for value in decoded.values()):
        raise RuntimeError('Expected greeter selectors not found in the installed stylesheets.')
    if any(MARKER in value for value in decoded.values()):
        raise RuntimeError('The input theme is already Lavender-patched; use the stored original or reinstall GNOME Shell.')
    # Put the PNG beside the CSS, using exactly that resource namespace.
    image_resource = str(PurePosixPath(css_paths[0]).parent / IMAGE_NAME)
    if image_resource in originals:
        raise RuntimeError('The requested wallpaper resource already exists.')
    for mode, image in [('day', day_image), ('night', night_image)]:
        png = image.read_bytes()
        if len(png) < 24 or not png.startswith(b'\x89PNG\r\n\x1a\n') or png[12:16] != b'IHDR':
            raise RuntimeError(f'{image} is not a valid-looking PNG.')
        data = dict(originals)
        data[image_resource] = png
        for name in css_paths:
            data[name] = (decoded[name] + '\n' + css_overlay(mode, image_resource) + quick_overlay(mode) + calendar_overlay(mode)).encode()
        with tempfile.TemporaryDirectory(prefix='build-', dir=directory) as build:
            build = Path(build)
            # Each alias preserves the complete resource path. This also
            # preserves already-compiled SVG, CSS, PNG and other resources.
            xml = ET.Element('gresources')
            prefix = ET.SubElement(xml, 'gresource', prefix='/')
            for name, content in sorted(data.items()):
                relative = name.lstrip('/')
                target = build / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                entry = ET.SubElement(prefix, 'file', alias=relative)
                entry.text = relative
            manifest = build / 'theme.xml'
            ET.ElementTree(xml).write(manifest, encoding='utf-8', xml_declaration=True)
            target = directory / f'{mode}.gresource'
            run('/usr/bin/glib-compile-resources', manifest, '--sourcedir', build, '--target', target)
            # Verify every resource is present, and every byte expected
            # (including ALL unmodified system assets) is retained.
            if set(names(target)) != set(data):
                raise RuntimeError(f'{mode}: resource paths changed during compilation.')
            for name, wanted in data.items():
                if extract(target, name) != wanted:
                    raise RuntimeError(f'{mode}: resource verification failed for {name}.')
        print(f'{mode.title()} variant built and verified ({len(data)} resource files).', flush=True)

def atomic_write(dest, data, mode):
    with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=f'.{dest.name}.', delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), mode)
            os.fsync(f.fileno())
            os.replace(temp, dest)
        finally:
            temp.unlink(missing_ok=True)

def current_store():
    return STATE / version()

def read_record(store, expected_version=None):
    record = json.loads((store / 'manifest.json').read_text())
    if record.get('version') != (expected_version or store.name):
        raise RuntimeError('Backup manifest package version does not match.')
    expected = record['hashes']
    for mode in ('original', 'day', 'night'):
        if file_hash(store / f'{mode}.gresource') != expected[mode]:
            raise RuntimeError(f'Checksum mismatch in stored {mode} resource. Not applying.')
    return expected

def live_check():
    if LIVE.is_symlink() or not LIVE.is_file():
        raise RuntimeError(f'Expected a regular theme resource at {LIVE}; refusing to follow a symlink.')
    if PACMAN_LOCK.exists():
        raise RuntimeError('A pacman transaction is active; try again after it completes.')

def apply(store, mode):
    live_check()
    if version() != store.name:
        raise RuntimeError('GNOME Shell package changed; run install again to rebuild.')
    expected = read_record(store)
    live = file_hash(LIVE)
    if live not in expected.values():
        raise RuntimeError('The active theme has changed outside Lavender. Refusing to overwrite it.')
    if live == expected[mode]:
        print(f'{mode.title()} theme is already selected.')
        return
    # Do not overwrite package updates or a competing theme change.
    live_check()
    if version() != store.name or file_hash(LIVE) != live:
        raise RuntimeError('The active theme changed while preparing the update.')
    atomic_write(LIVE, (store / f'{mode}.gresource').read_bytes(), stat.S_IMODE(LIVE.stat().st_mode))
    if file_hash(LIVE) != expected[mode]:
        raise RuntimeError('Unexpected checksum after theme selection. See recovery instructions.')
    print(f'{mode.title()} theme selected for the next GNOME greeter start.')

def local_mode():
    return 'day' if 6 <= dt.datetime.now().hour < 18 else 'night'

def install(day_image, night_image):
    live_check()
    store = current_store()
    if store.exists():
        expected = read_record(store)
        if file_hash(LIVE) not in expected.values():
            raise RuntimeError('Theme changed outside Lavender; do not overwrite it. Restore or rebuild from a clean package.')
        print('Existing verified day and night variants found; keeping the original backup.')
    else:
        if not day_image.is_file() or not night_image.is_file():
            raise RuntimeError(f'Wallpapers missing. Supply --day-image and --night-image.\nDay: {day_image}\nNight: {night_image}')
        with tempfile.TemporaryDirectory(prefix='prepare-', dir=STATE) as temp:
            temp = Path(temp)
            original = temp / 'original.gresource'
            original.write_bytes(LIVE.read_bytes())
            build_variants(original, day_image, night_image, temp)
            hashes = {mode: file_hash(temp / f'{mode}.gresource') for mode in ('original','day','night')}
            (temp / 'manifest.json').write_text(json.dumps({'version':store.name,'hashes':hashes},indent=2))
            live_check()
            if version() != store.name or file_hash(LIVE) != hashes['original']:
                raise RuntimeError('Installed resource changed during build. Original left untouched.')
            os.replace(temp, store)
        print(f'Original backup: {store / "original.gresource"}')
    # The installed command is root-owned, independent of the Downloads folder.
    atomic_write(COMMAND, Path(__file__).resolve().read_bytes(), 0o755)
    apply(store, local_mode())
    print('Save your work, then log out and back in (or reboot) to preview. No session was restarted.')

def upgrade(day_image, night_image):
    """Build and verify replacements before making any changes to the live theme."""
    live_check()
    store = current_store()
    if not store.exists():
        install(day_image, night_image)
        return
    prior = read_record(store)
    if file_hash(LIVE) not in prior.values():
        raise RuntimeError('Active theme changed outside Lavender; refusing to replace it.')
    if not day_image.is_file() or not night_image.is_file():
        raise RuntimeError(f'Wallpapers not found: {day_image} and {night_image}')
    with tempfile.TemporaryDirectory(prefix='contrast-', dir=STATE) as temp:
        temp = Path(temp)
        original = temp / 'original.gresource'
        original.write_bytes((store / 'original.gresource').read_bytes())
        build_variants(original, day_image, night_image, temp)
        checksums = {mode: file_hash(temp / f'{mode}.gresource') for mode in ('original','day','night')}
        (temp/'manifest.json').write_text(json.dumps({'version':store.name,'hashes':checksums},indent=2))
        # Restore the exact verified original before swapping stored variants.
        # If an interruption occurs, the unpackaged theme remains safe.
        apply(store,'original')
        archive = STATE / f'{store.name}.previous-{dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")}'
        os.replace(store,archive)
        try:
            os.replace(temp,store)
        except OSError:
            os.replace(archive,store)
            raise
        print(f'Previous variants saved at {archive}')
    atomic_write(COMMAND, Path(__file__).resolve().read_bytes(), 0o755)
    apply(store,local_mode())
    print('Studio visual refresh installed. Any existing Lavender schedule was preserved.')
    print('Save work and log out, or reboot, to see the updated greeter.')

PANEL_MARKER = '/* LAVENDER-GDM PANEL SYNC BEGIN */'
PANEL_END = '/* LAVENDER-GDM PANEL SYNC END */'

def desktop_theme_paths(mode):
    # Prefer the user's existing day/night Quick Settings theme copies.
    home = Path(pwd.getpwnam(os.environ.get('SUDO_USER', 'root')).pw_dir)
    name = 'Smoky-Lavender-Pearl-Shell' if mode == 'day' else 'Smoky-Lavender-Midnight-Shell'
    white = 'WhiteSur-Light-solid' if mode == 'day' else 'WhiteSur-Dark-solid'
    for theme in (name, white):
        for root in (home/'.themes', home/'.local/share/themes', Path('/usr/share/themes')):
            yield root/theme/'gnome-shell/gnome-shell.css'

def parse_color(value):
    """Accept only literal CSS colours; never copy URLs or arbitrary CSS."""
    if value is None:
        return None
    v = value.strip().lower().removesuffix('!important').strip()
    named = {'black':(0,0,0,1), 'white':(255,255,255,1),
             'transparent':(0,0,0,0)}
    if v in named:
        return named[v]
    if re.fullmatch(r'#[0-9a-f]{3,8}',v):
        h = v[1:]
        if len(h) in (3,4):
            h = ''.join(c*2 for c in h)
        if len(h) in (6,8):
            return (*[int(h[i:i+2],16) for i in (0,2,4)],int(h[6:8],16)/255 if len(h)==8 else 1)
    m = re.fullmatch(r'rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*(\d*\.?\d+))?\s*\)',v)
    if m:
        r,g,b = map(int,m.groups()[:3])
        a = float(m.group(4)) if m.group(4) is not None else 1
        if max(r,g,b)<=255 and 0<=a<=1:
            return r,g,b,a
    return None

def hex_color(rgb):
    return '#' + ''.join(f'{int(x):02X}' for x in rgb[:3])

def luminance(rgb):
    def lin(n):
        n = n/255
        return n/12.92 if n<=0.04045 else ((n+0.055)/1.055)**2.4
    return sum(a*lin(c) for a,c in zip((0.2126,0.7152,0.0722),rgb))

def contrast(a,b):
    x,y=sorted((luminance(a),luminance(b)))
    return (y+0.05)/(x+0.05)

def pick_panel_colors(css, mode):
    fallback_bg = (238,234,243,1) if mode=='day' else (37,36,42,1)
    fallback_fg = (37,36,42,1) if mode=='day' else (238,234,243,1)
    found_bg = found_fg = False
    bg,fg=fallback_bg,fallback_fg
    data=re.sub(r'/\*.*?\*/','',css,flags=re.S)
    for selectors,body in re.findall(r'([^{}]+)\{([^{}]*)\}',data):
        sel={x.strip() for x in selectors.split(',')}
        declarations={}
        for decl in body.split(';'):
            if ':' in decl:
                key,val=decl.split(':',1)
                declarations[key.strip()]=val.strip()
        if '#panel' in sel:
            color = parse_color(declarations.get('background-color',declarations.get('background')))
            if color and color[3]>=0.1:
                bg=color
                found_bg=True
            ink = parse_color(declarations.get('color'))
            if ink and ink[3]>=0.4:
                fg=ink
                found_fg=True
        if ('#panel .panel-button' in sel or '.panel-button' in sel or '#panel .system-status-icon' in sel):
            ink = parse_color(declarations.get('color'))
            if ink and ink[3]>=0.4:
                fg=ink
                found_fg=True
    # Use opaque versions of the desktop colors on the secure screen.
    # Preserve source hue but do not let the wallpaper swallow the icons.
    if contrast(bg,fg)<4.5:
        fg=max(((37,36,42,1),(238,234,243,1),(0,0,0,1),(255,255,255,1)),
               key=lambda rgb: contrast(bg,rgb))
        found_fg=False
    hover=tuple(round(bg[i]*0.88+fg[i]*0.12) for i in range(3))
    return hex_color(bg),hex_color(fg),hex_color(hover),found_bg,found_fg

def panel_overlay(mode):
    source = next((path for path in desktop_theme_paths(mode) if path.is_file()),None)
    content = ''
    if source:
        try:
            content = source.read_text(encoding='utf-8')
        except (OSError,UnicodeError):
            source=None
    bg,fg,hover,found_bg,found_fg = pick_panel_colors(content,mode)
    print(f'{mode.title()} panel: {bg} / {fg} ({"desktop CSS: "+str(source) if source else "Smoky Lavender fallback"})',flush=True)
    if not found_bg or not found_fg:
        print('  Some source colors could not be used literally; contrast-safe defaults applied.',flush=True)
    selectors = ('#panel.login-screen','#panel.unlock-screen','#panel.lock-screen')
    rows = ',\n'.join(selectors)
    controls = ',\n'.join(f'{p} {q}' for p in selectors for q in
                           ('.panel-button','.panel-button StIcon','.panel-button StLabel','.system-status-icon'))
    hover_selectors = ',\n'.join(f'{p} .panel-button:{q}' for p in selectors for q in ('hover','focus','active'))
    return f"""
{PANEL_MARKER}
{rows} {{
    background-color: {bg} !important;
    background-gradient-direction: none;
    color: {fg} !important;
    box-shadow: 0 1px 3px rgba(0,0,0,0.21);
}}
{controls} {{
    color: {fg} !important;
    text-shadow: none;
}}
{hover_selectors} {{
    background-color: {hover};
    color: {fg} !important;
    border-radius: 12px;
}}
{PANEL_END}
"""

QUICK_MARKER = '/* LAVENDER-GDM QUICK SETTINGS BEGIN */'
QUICK_END = '/* LAVENDER-GDM QUICK SETTINGS END */'
# Same palette and stylesheet as the user's desktop Quick Settings theme.
# Embedded rather than loading arbitrary user-owned CSS into the greeter.
QUICK_PALETTES = {'day': {'PANEL': '#F8F7FA',
         'TEXT': '#383838',
         'EDGE': '#D9D3E2',
         'SHADOW': 'rgba(35, 31, 45, 0.22)',
         'CARD': '#EDE9F2',
         'HOVER': '#E2DCEB',
         'PRESSED': '#D5CDE5',
         'ACCENT': '#625B74',
         'ON_ACCENT': '#FFFFFF',
         'ACCENT_HOVER': '#726983',
         'ACCENT_PRESS': '#514963',
         'ACCENT_END': '#554E68',
         'FOCUS': '#625B74',
         'DISABLED': '#E5E1EC',
         'DISABLED_TEXT': '#756D82',
         'TRACK': '#D5CDE5',
         'SUBMENU': '#FFFFFF'},
 'night': {'PANEL': '#25242A',
           'TEXT': '#EEEAF3',
           'EDGE': '#45424D',
           'SHADOW': 'rgba(0, 0, 0, 0.44)',
           'CARD': '#38353F',
           'HOVER': '#474250',
           'PRESSED': '#51485F',
           'ACCENT': '#C7C2D9',
           'ON_ACCENT': '#25242A',
           'ACCENT_HOVER': '#D5CFE5',
           'ACCENT_PRESS': '#B3AACB',
           'ACCENT_END': '#AFA8C6',
           'FOCUS': '#C7C2D9',
           'DISABLED': '#38353F',
           'DISABLED_TEXT': '#A9A4B5',
           'TRACK': '#45424D',
           'SUBMENU': '#303037'}}
QUICK_TEMPLATE = r"""/* Smoky Lavender Quick Settings — applies only to the shell system menu.
   Native controls, permissions, menu actions and applets remain unchanged. */
.quick-settings {
  background-color: @PANEL@ !important;
  color: @TEXT@;
  border: 1px solid @EDGE@;
  border-radius: 24px;
  padding: 13px;
  box-shadow: 0 8px 28px @SHADOW@;
}
.quick-settings-grid {
  spacing-rows: 9px;
  spacing-columns: 9px;
}

/* Compact, card-shaped controls rather than elongated pills. */
.quick-settings .quick-toggle,
.quick-settings .quick-menu-toggle,
.quick-settings .quick-toggle-has-menu {
  border-radius: 15px;
  min-height: 44px;
}
.quick-settings .quick-toggle,
.quick-settings .quick-toggle.button {
  background-color: @CARD@ !important;
  color: @TEXT@ !important;
  border-color: @EDGE@;
  box-shadow: none;
  text-shadow: none;
}
.quick-settings .quick-toggle:hover,
.quick-settings .quick-toggle.button:hover {
  background-color: @HOVER@ !important;
  color: @TEXT@ !important;
}
.quick-settings .quick-toggle:active,
.quick-settings .quick-toggle.button:active {
  background-color: @PRESSED@ !important;
  color: @TEXT@ !important;
}
.quick-settings .quick-toggle:checked,
.quick-settings .quick-toggle.button:checked,
.quick-settings .quick-toggle-has-menu:checked .quick-toggle,
.quick-settings .quick-menu-toggle:checked {
  background-color: @ACCENT@ !important;
  color: @ON_ACCENT@ !important;
}
.quick-settings .quick-toggle:checked:hover,
.quick-settings .quick-toggle.button:checked:hover,
.quick-settings .quick-toggle-has-menu:checked .quick-toggle:hover,
.quick-settings .quick-menu-toggle:checked:hover {
  background-color: @ACCENT_HOVER@ !important;
  color: @ON_ACCENT@ !important;
}
.quick-settings .quick-toggle:checked:active,
.quick-settings .quick-toggle.button:checked:active,
.quick-settings .quick-toggle-has-menu:checked .quick-toggle:active {
  background-color: @ACCENT_PRESS@ !important;
  color: @ON_ACCENT@ !important;
}
.quick-settings .quick-toggle:focus,
.quick-settings .quick-toggle.button:focus {
  box-shadow: inset 0 0 0 2px @FOCUS@ !important;
}
.quick-settings .quick-toggle:checked:focus,
.quick-settings .quick-toggle-has-menu:checked .quick-toggle:focus {
  box-shadow: inset 0 0 0 2px @ON_ACCENT@ !important;
}
.quick-settings .quick-toggle:insensitive,
.quick-settings .quick-toggle.button:insensitive,
.quick-settings .quick-toggle:checked:insensitive {
  background-color: @DISABLED@ !important;
  color: @DISABLED_TEXT@ !important;
}

/* Current GNOME 51 split toggles, plus preceding WhiteSur selectors.
   Preserve distinct click targets for toggle and submenu. */
.quick-settings .quick-toggle > StBoxLayout {
  spacing: 8px;
}
.quick-settings .quick-toggle .quick-toggle-label,
.quick-settings .quick-toggle .quick-toggle-title {
  font-weight: 600;
}
.quick-settings .quick-toggle .quick-toggle-subtitle {
  font-weight: 400;
}
.quick-settings .quick-toggle .quick-toggle-icon {
  icon-size: 17px;
}
.quick-settings .quick-toggle-has-menu .quick-toggle:ltr {
  border-radius: 15px 0 0 15px;
}
.quick-settings .quick-toggle-has-menu .quick-toggle:rtl {
  border-radius: 0 15px 15px 0;
}
.quick-settings .quick-toggle-has-menu .quick-toggle:ltr:last-child,
.quick-settings .quick-toggle-has-menu .quick-toggle:rtl:last-child {
  border-radius: 15px;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button,
.quick-settings .quick-menu-toggle .quick-toggle-arrow-button {
  background-color: @CARD@ !important;
  color: @TEXT@ !important;
  box-shadow: none;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:ltr,
.quick-settings .quick-menu-toggle .quick-toggle-arrow-button:ltr {
  border-radius: 0 15px 15px 0;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:rtl,
.quick-settings .quick-menu-toggle .quick-toggle-arrow-button:rtl {
  border-radius: 15px 0 0 15px;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:hover,
.quick-settings .quick-menu-toggle .quick-toggle-arrow-button:hover {
  background-color: @HOVER@ !important;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:checked,
.quick-settings .quick-toggle-has-menu:checked .quick-toggle-menu-button,
.quick-settings .quick-menu-toggle:checked .quick-toggle-arrow-button {
  background-color: @ACCENT_END@ !important;
  color: @ON_ACCENT@ !important;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:checked:hover,
.quick-settings .quick-toggle-has-menu:checked .quick-toggle-menu-button:hover,
.quick-settings .quick-menu-toggle:checked .quick-toggle-arrow-button:hover {
  background-color: @ACCENT_HOVER@ !important;
  color: @ON_ACCENT@ !important;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:focus,
.quick-settings .quick-menu-toggle .quick-toggle-arrow-button:focus {
  box-shadow: inset 0 0 0 2px @FOCUS@ !important;
}
.quick-settings .quick-toggle-has-menu:checked .quick-toggle-menu-button:focus,
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:checked:focus {
  box-shadow: inset 0 0 0 2px @ON_ACCENT@ !important;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:insensitive,
.quick-settings .quick-toggle-has-menu .quick-toggle-menu-button:checked:insensitive,
.quick-settings .quick-menu-toggle .quick-toggle-arrow-button:insensitive {
  color: @DISABLED_TEXT@ !important;
  background-color: @DISABLED@ !important;
}
.quick-settings .quick-toggle-has-menu .quick-toggle-separator {
  background-color: @EDGE@;
}
.quick-settings .quick-toggle-has-menu:checked .quick-toggle-separator {
  background-color: @ACCENT_END@;
}

/* The battery readout and system buttons retain their original actions. */
.quick-settings .quick-settings-system-item > StBoxLayout {
  spacing: 8px;
}
.quick-settings .quick-settings-system-item .icon-button,
.quick-settings .quick-settings-system-item .power-item {
  background-color: @CARD@ !important;
  color: @TEXT@ !important;
  border-radius: 14px;
  box-shadow: none;
}
.quick-settings .quick-settings-system-item .icon-button:hover,
.quick-settings .quick-settings-system-item .power-item:hover {
  background-color: @HOVER@ !important;
}
.quick-settings .quick-settings-system-item .icon-button:focus,
.quick-settings .quick-settings-system-item .power-item:focus {
  box-shadow: inset 0 0 0 2px @FOCUS@ !important;
}
.quick-settings .quick-settings-system-item .power-item:insensitive {
  background-color: @CARD@ !important;
  color: @TEXT@ !important;
}

/* Volume/brightness tracks: St's GNOME Shell slider properties, not GTK CSS. */
.quick-settings .quick-slider .slider {
  -barlevel-background-color: @TRACK@;
  -barlevel-active-background-color: @ACCENT@;
  -barlevel-border-color: transparent;
  -barlevel-active-border-color: transparent;
  -barlevel-height: 9px;
  -slider-handle-radius: 8px;
  color: @ACCENT@;
}
.quick-settings .quick-slider .slider-bin {
  border-radius: 14px;
}
.quick-settings .quick-slider .icon-button {
  color: @TEXT@ !important;
  background-color: transparent;
  border-radius: 11px;
}
.quick-settings .quick-slider .icon-button:hover {
  background-color: @HOVER@;
}
.quick-settings .quick-slider .slider-bin:focus {
  box-shadow: inset 0 0 0 2px @FOCUS@ !important;
}

/* Expanded Wi-Fi, audio, power and Bluetooth menus. */
.quick-settings .quick-toggle-menu,
.quick-toggle-menu {
  background-color: @SUBMENU@ !important;
  color: @TEXT@ !important;
  border: 1px solid @EDGE@;
  border-radius: 17px;
  box-shadow: none;
}
.quick-toggle-menu .popup-menu-item {
  border-radius: 10px !important;
}
.quick-toggle-menu .popup-menu-item:hover,
.quick-toggle-menu .popup-menu-item:focus,
.quick-toggle-menu .popup-menu-item.selected {
  background-color: @HOVER@ !important;
  color: @TEXT@ !important;
}
.quick-toggle-menu .header .icon {
  border-radius: 12px;
  background-color: @CARD@ !important;
  color: @TEXT@ !important;
}
.quick-toggle-menu .header .icon.active {
  background-color: @ACCENT@ !important;
  color: @ON_ACCENT@ !important;
}
"""

def quick_overlay(mode):
    palette = QUICK_PALETTES[mode]
    keys = set(re.findall(r'@([A-Z_]+)@', QUICK_TEMPLATE))
    if keys != set(palette):
        raise RuntimeError('Quick Settings palette is incomplete.')
    css = re.sub(r'@([A-Z_]+)@', lambda match: palette[match.group(1)], QUICK_TEMPLATE)
    return "\n" + QUICK_MARKER + "\n" + css.rstrip() + "\n" + QUICK_END + "\n"

CALENDAR_MARKER = '/* LAVENDER-GDM CALENDAR BEGIN */'
CALENDAR_END = '/* LAVENDER-GDM CALENDAR END */'

def calendar_desktop_style(mode):
    """Use safe literal colors and corner radii from known desktop themes.

    Never import the user's complete stylesheet into a privileged greeter.
    No URLs, selectors, font paths, visibility rules or arbitrary CSS are
    carried from the desktop theme into the GDM resource.
    """
    palette = QUICK_PALETTES[mode].copy()
    radii = {'PANEL_RADIUS': 22, 'CARD_RADIUS': 16, 'DAY_RADIUS': 12}
    rules = {}
    source = None
    for path in desktop_theme_paths(mode):
        try:
            if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
                continue
            css = path.read_text(encoding='utf-8')
        except (OSError, UnicodeError):
            continue
        source = path
        css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
        for selectors, declarations in re.findall(r'([^{}]+)\{([^{}]*)\}', css):
            values = {}
            for decl in declarations.split(';'):
                if ':' in decl:
                    key, value = decl.split(':', 1)
                    values[key.strip()] = value.strip().removesuffix('!important').strip()
            for selector in selectors.split(','):
                selector = selector.strip()
                rules.setdefault(selector, {}).update(values)
        break

    def value(selectors, *properties):
        for selector in selectors:
            for prop in properties:
                item = rules.get(selector, {}).get(prop)
                if item is not None:
                    yield item

    def color(selectors, *properties):
        for item in value(selectors, *properties):
            rgb = parse_color(item)
            if rgb is not None and rgb[3] >= 0.94:
                return hex_color(rgb)
        return None

    def readable(fg, backgrounds):
        if not fg:
            return False
        return all(contrast(parse_color(fg), parse_color(bg)) >= 4.5 for bg in backgrounds)

    def themed_pair(selectors, surface, ink):
        background = color(selectors, 'background-color', 'background') or palette[surface]
        foreground = color(selectors, 'color') or palette[ink]
        if not readable(foreground, [background]):
            # Never allow white-on-white or black-on-black on the lockscreen.
            alternatives = (palette[ink], '#25242A', '#FFFFFF')
            foreground = max(alternatives,
                             key=lambda x: contrast(parse_color(x), parse_color(background)))
        palette[surface], palette[ink] = background, foreground

    themed_pair(('#calendarArea', '.datemenu-popover .popup-menu-content',
                 '.popup-menu-content', '.popup-menu-boxpointer'), 'PANEL', 'TEXT')
    # Calendar card/day text should work against both the popup and the grid.
    own_card = color(('#calendarArea .calendar', '.calendar'), 'background-color', 'background')
    if own_card:
        palette['CARD'] = own_card
    elif not readable(palette['TEXT'], [palette['CARD']]):
        palette['CARD'] = palette['PANEL']
    day_text = color(('.calendar-day-base', '.calendar-day', '.calendar'), 'color')
    if readable(day_text, [palette['CARD'], palette['PANEL']]):
        palette['TEXT'] = day_text
    if not readable(palette['TEXT'], [palette['CARD']]):
        palette['CARD'] = palette['PANEL']

    themed_pair(('.calendar-today', '.calendar-day-base.calendar-today',
                 '.calendar-today:selected', '.calendar-day-base:selected'), 'ACCENT', 'ON_ACCENT')
    # Hover/pressed/muted colors must be readable after adapting the surface.
    for key in ('HOVER', 'PRESSED', 'DISABLED'):
        if not readable(palette['TEXT'], [palette[key]]):
            palette[key] = palette['CARD']
    if not readable(palette['DISABLED_TEXT'], [palette['CARD'], palette['PANEL']]):
        palette['DISABLED_TEXT'] = palette['TEXT']
    # The GDM base theme can still paint dark pill backgrounds on the
    # month and weekday labels. Use an explicit, checked surface/text
    # pair for those labels, not the inherited/pre-existing background.
    header_bg = palette['CARD']
    header_fg = palette['TEXT']
    if contrast(parse_color(header_fg), parse_color(header_bg)) < 7:
        header_fg = max(('#25242A', '#FFFFFF', '#000000'),
                        key=lambda fg: contrast(parse_color(fg), parse_color(header_bg)))
    if contrast(parse_color(header_fg), parse_color(header_bg)) < 7:
        header_bg = QUICK_PALETTES[mode]['CARD']
        header_fg = QUICK_PALETTES[mode]['TEXT']
    palette['HEADER_BG'], palette['HEADER_TEXT'] = header_bg, header_fg

    # Adjacent-month numbers stay visually secondary, but do not fade
    # toward the card surface. Use normal text if no readable muted color
    # can be found. The native calendar remains responsible for selection.
    muted = '#514959' if mode == 'day' else '#D2CBDF'
    candidates = [muted, palette['DISABLED_TEXT'], palette['TEXT'],
                  '#000000', '#FFFFFF']
    calendar_bg = palette['CARD']
    palette['ADJACENT_TEXT'] = next(
        (fg for fg in candidates if contrast(parse_color(fg), parse_color(calendar_bg)) >= 7),
        max(candidates, key=lambda fg: contrast(parse_color(fg), parse_color(calendar_bg))))
    palette['FOCUS'] = palette['ACCENT']
    if not readable(palette['ON_ACCENT'], [palette['ACCENT_HOVER']]):
        palette['ACCENT_HOVER'] = palette['ACCENT']

    for key, selectors in (
        ('PANEL_RADIUS', ('#calendarArea', '.popup-menu-content')),
        ('CARD_RADIUS', ('.calendar', '.datemenu-today-button')),
        ('DAY_RADIUS', ('.calendar-day-base', '.calendar-day'))):
        for item in value(selectors, 'border-radius'):
            m = re.fullmatch(r'([0-9]{1,2})(?:px)?', item)
            if m and 6 <= int(m.group(1)) <= 32:
                radii[key] = int(m.group(1))
                break
    palette.update({k: f'{v}px' for k,v in radii.items()})
    return palette, source

CALENDAR_TEMPLATE = r"""
/* Calendar content only — native session policies and event data unchanged. */
#calendarArea {
    background-color: @PANEL@ !important;
    color: @TEXT@ !important;
    border: 1px solid @EDGE@;
    border-radius: @PANEL_RADIUS@;
    padding: 10px;
    box-shadow: 0 4px 16px @SHADOW@;
    text-shadow: none;
}
#calendarArea .datemenu-calendar-column,
#calendarArea .datemenu-displays-box {
    color: @TEXT@ !important;
    spacing: 8px;
}
#calendarArea .calendar,
#calendarArea .datemenu-today-button,
#calendarArea .events-button,
#calendarArea .world-clocks-button,
#calendarArea .weather-button,
#calendarArea .message {
    background-color: @CARD@ !important;
    color: @TEXT@ !important;
    border-radius: @CARD_RADIUS@;
    border: 1px solid @EDGE@;
    box-shadow: none;
}
#calendarArea .calendar {
    padding: 8px;
}
#calendarArea .datemenu-today-button,
#calendarArea .events-button,
#calendarArea .world-clocks-button,
#calendarArea .weather-button {
    padding: 9px;
}
#calendarArea .datemenu-today-button:hover,
#calendarArea .datemenu-today-button:focus,
#calendarArea .events-button:hover,
#calendarArea .world-clocks-button:hover,
#calendarArea .weather-button:hover,
#calendarArea .message:hover {
    background-color: @HOVER@ !important;
    color: @TEXT@ !important;
}
#calendarArea .datemenu-today-button .day-label,
#calendarArea .datemenu-today-button .date-label,
#calendarArea .calendar-month-label,
#calendarArea .events-button .events-title,
#calendarArea .world-clocks-button .world-clocks-header,
#calendarArea .weather-button .weather-header,
#calendarArea .message-title,
#calendarArea .message-body {
    color: @TEXT@ !important;
    text-shadow: none;
}
#calendarArea .calendar-month-label {
    font-weight: bold;
}
#calendarArea .calendar-day-heading,
#calendarArea .calendar-week-number {
    color: @DISABLED_TEXT@ !important;
    font-weight: bold;
}
#calendarArea .calendar-day-base,
#calendarArea .calendar-day {
    color: @TEXT@ !important;
    background-color: transparent;
    border-radius: @DAY_RADIUS@;
    text-shadow: none;
}
#calendarArea .calendar-other-month,
#calendarArea .calendar-day-base:insensitive {
    color: @DISABLED_TEXT@ !important;
}
#calendarArea .calendar-day-with-events {
    font-weight: bold;
}
#calendarArea .calendar-day-base:hover,
#calendarArea .calendar-day:hover {
    color: @TEXT@ !important;
    background-color: @HOVER@ !important;
}
#calendarArea .calendar-day-base:focus,
#calendarArea .calendar-day:focus {
    box-shadow: inset 0 0 0 2px @FOCUS@;
}
#calendarArea .calendar-day-base:selected,
#calendarArea .calendar-day:selected,
#calendarArea .calendar-today,
#calendarArea .calendar-today:selected {
    background-color: @ACCENT@ !important;
    color: @ON_ACCENT@ !important;
    font-weight: bold;
}
#calendarArea .calendar-day-base:selected:hover,
#calendarArea .calendar-day:selected:hover,
#calendarArea .calendar-today:hover,
#calendarArea .calendar-today:focus {
    background-color: @ACCENT_HOVER@ !important;
    color: @ON_ACCENT@ !important;
    box-shadow: inset 0 0 0 2px @ON_ACCENT@;
}
#calendarArea .pager-button,
#calendarArea .calendar-change-month-back,
#calendarArea .calendar-change-month-forward {
    color: @TEXT@ !important;
    background-color: transparent;
    border-radius: @DAY_RADIUS@;
}
#calendarArea .pager-button:hover,
#calendarArea .pager-button:focus,
#calendarArea .calendar-change-month-back:hover,
#calendarArea .calendar-change-month-forward:hover {
    background-color: @HOVER@ !important;
    color: @TEXT@ !important;
}
#calendarArea .message-list,
#calendarArea .message-list-placeholder,
#calendarArea .message-list-placeholder StLabel,
#calendarArea .message-list-placeholder StIcon {
    color: @TEXT@ !important;
}
#calendarArea .message-list-clear-button {
    border-radius: @DAY_RADIUS@;
    background-color: @CARD@ !important;
    color: @TEXT@ !important;
}
#calendarArea .message-list-clear-button:hover,
#calendarArea .message-list-clear-button:focus {
    background-color: @HOVER@ !important;
    color: @TEXT@ !important;
}

/* Readability repair: GNOME's header labels can retain dark pill fills
   even after the card switches to the Pearl theme. Set both colors,
   and remove legacy gradients, images and shadows from these labels. */
#calendarArea .calendar-month-label,
#calendarArea .calendar .calendar-month-label,
#calendarArea .calendar-day-heading,
#calendarArea .calendar .calendar-day-heading,
#calendarArea .calendar-day-base.calendar-day-heading,
#calendarArea .calendar .calendar-day-base.calendar-day-heading,
#calendarArea .calendar-week-number,
#calendarArea .calendar .calendar-week-number,
#calendarArea .calendar-day-base.calendar-week-number {
    background-color: @HEADER_BG@ !important;
    background-image: none !important;
    background-gradient-direction: none;
    color: @HEADER_TEXT@ !important;
    border-color: transparent !important;
    box-shadow: none !important;
    text-shadow: none !important;
    font-weight: bold;
}
#calendarArea .calendar-month-label StLabel,
#calendarArea .calendar-day-heading StLabel,
#calendarArea .calendar-week-number StLabel {
    background-color: transparent !important;
    color: @HEADER_TEXT@ !important;
    text-shadow: none !important;
}
#calendarArea .calendar-other-month,
#calendarArea .calendar .calendar-other-month,
#calendarArea .calendar-day-base.calendar-other-month,
#calendarArea .calendar .calendar-day-base.calendar-other-month {
    color: @ADJACENT_TEXT@ !important;
    text-shadow: none !important;
}
/* Keep selected dates legible even when they are outside this month. */
#calendarArea .calendar .calendar-day-base.calendar-other-month:selected,
#calendarArea .calendar-day-base.calendar-other-month:selected,
#calendarArea .calendar .calendar-today,
#calendarArea .calendar .calendar-today:selected {
    background-color: @ACCENT@ !important;
    color: @ON_ACCENT@ !important;
}
"""

def calendar_overlay(mode):
    palette, source = calendar_desktop_style(mode)
    print(f'{mode.title()} calendar source: {source if source else "Smoky Lavender palette"}', flush=True)
    css = re.sub(r'@([A-Z_]+)@', lambda match: palette[match.group(1)], CALENDAR_TEMPLATE)
    return '\n' + CALENDAR_MARKER + '\n' + css.strip() + '\n' + CALENDAR_END + '\n'

def refresh_css(overlay_function, marker, end_marker, label):
    """Modify only CSS in the verified existing day/night resource variants."""
    live_check()
    store = current_store()
    if not store.exists():
        raise RuntimeError('Install Lavender GDM Studio first; no existing verified resource variants found.')
    prior=read_record(store)
    if file_hash(LIVE) not in prior.values():
        raise RuntimeError('Active theme changed outside Lavender; refusing to overwrite it.')
    mode_before=next((name for name in ('day','night') if file_hash(LIVE)==prior[name]),local_mode())
    with tempfile.TemporaryDirectory(prefix='css-refresh-',dir=STATE) as temp:
        temp=Path(temp)
        (temp/'original.gresource').write_bytes((store/'original.gresource').read_bytes())
        for mode in ('day','night'):
            bundle=store/f'{mode}.gresource'
            data={name:extract(bundle,name) for name in names(bundle)}
            css_paths=[name for name in data if PurePosixPath(name).name in CSS_NAMES]
            if not css_paths:
                raise RuntimeError('No recognized CSS in the current theme variant.')
            overlay=overlay_function(mode)
            for name in css_paths:
                css=data[name].decode('utf-8')
                if css.count(marker) != css.count(end_marker):
                    raise RuntimeError('Incomplete managed CSS marker; refusing to edit.')
                css=re.sub(re.escape(marker)+r'.*?'+re.escape(end_marker),'',css,flags=re.S)
                data[name]=(css.rstrip()+'\n'+overlay).encode()
            with tempfile.TemporaryDirectory(prefix='build-',dir=temp) as building:
                building=Path(building)
                xml=ET.Element('gresources')
                prefix=ET.SubElement(xml,'gresource',prefix='/')
                for name,content in sorted(data.items()):
                    relative=name.lstrip('/')
                    dest=building/relative
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    dest.write_bytes(content)
                    ET.SubElement(prefix,'file',alias=relative).text=relative
                manifest=building/'theme.xml'
                ET.ElementTree(xml).write(manifest,encoding='utf-8',xml_declaration=True)
                target=temp/f'{mode}.gresource'
                run('/usr/bin/glib-compile-resources',manifest,'--sourcedir',building,'--target',target)
                if set(names(target))!=set(data):
                    raise RuntimeError(f'{mode}: resource paths changed during compilation.')
                for name,wanted in data.items():
                    if extract(target,name)!=wanted:
                        raise RuntimeError(f'{mode}: resource verification failed: {name}')
            print(f'{mode.title()}: verified all resources; existing login styles retained.',flush=True)
        hashes={mode:file_hash(temp/f'{mode}.gresource') for mode in ('original','day','night')}
        if hashes == prior:
            print(f'{label} CSS is already up to date; previous recovery backup retained.')
        else:
            (temp/'manifest.json').write_text(json.dumps({'version':store.name,'hashes':hashes},indent=2))
            apply(store,'original')
            archive=STATE/f'{store.name}.previous-{dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")}'
            os.replace(store,archive)
            try:
                os.replace(temp,store)
            except OSError:
                os.replace(archive,store)
                raise
            print(f'Previous GDM theme preserved at {archive}')
    atomic_write(COMMAND,Path(__file__).resolve().read_bytes(),0o755)
    apply(store,mode_before)
    print(f'Login and lock-screen {label} styles installed. No authentication controls changed.')
    print('A session restart is needed to load the updated resource.')

def panel_refresh():
    refresh_css(panel_overlay, PANEL_MARKER, PANEL_END, 'panel')

def quick_settings_refresh():
    refresh_css(quick_overlay, QUICK_MARKER, QUICK_END, 'Quick Settings')

def calendar_refresh():
    refresh_css(calendar_overlay, CALENDAR_MARKER, CALENDAR_END, 'calendar')

def rollback():
    """Return to the most recent archived, verified theme for this package."""
    live_check()
    store = current_store()
    active = read_record(store)
    if file_hash(LIVE) not in active.values():
        raise RuntimeError('Active theme changed outside Lavender; refusing to rollback.')
    archives = sorted(STATE.glob(f'{store.name}.previous-*'), reverse=True)
    if not archives:
        raise RuntimeError('No previous Lavender theme exists for this GNOME version. Use restore for stock.')
    previous = archives[0]
    old = read_record(previous, expected_version=store.name)
    if old['original'] != active['original']:
        raise RuntimeError('Previous theme uses a different original base; refusing to swap.')
    mode = next((name for name in ('day','night') if file_hash(LIVE) == active[name]), local_mode())
    apply(store,'original')
    archive = STATE / f'{store.name}.previous-{dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")}'
    os.replace(store,archive)
    try:
        os.replace(previous,store)
    except OSError:
        os.replace(archive,store)
        raise
    apply(store,mode)
    print('Previous Lavender theme restored. Save work before logging out or rebooting.')

SERVICE = f"""[Unit]
Description=Select Smoky Lavender GNOME login theme by local time
Before=display-manager.service

[Service]
Type=oneshot
ExecStart={COMMAND} auto

[Install]
WantedBy=graphical.target
"""
TIMER = f"""[Unit]
Description=Smoky Lavender GDM day and night changes

[Timer]
OnCalendar=*-*-* 06:00:00
OnCalendar=*-*-* 18:00:00
Persistent=true
AccuracySec=1s
Unit={UNIT}.service

[Install]
WantedBy=timers.target
"""

def enable_auto():
    store = current_store()
    apply(store, local_mode())
    for suffix, content in [('service',SERVICE), ('timer',TIMER)]:
        dest = UNITS / f'{UNIT}.{suffix}'
        if dest.exists() and dest.read_text() != content:
            raise RuntimeError(f'Unexpected existing systemd unit {dest}; not overwriting.')
        atomic_write(dest, content.encode(), 0o644)
    run('/usr/bin/systemctl','daemon-reload')
    run('/usr/bin/systemctl','enable',f'{UNIT}.service')
    run('/usr/bin/systemctl','enable','--now',f'{UNIT}.timer')
    print('Automatic local-time selection enabled (06:00 Day, 18:00 Night; also at graphical boot).')
    print('A greeter already running may retain its theme until it is recreated.')

def disable_auto():
    for suffix, content in [('timer',TIMER),('service',SERVICE)]:
        path = UNITS / f'{UNIT}.{suffix}'
        if path.exists() and path.read_text() == content:
            run('/usr/bin/systemctl', 'disable', '--now', f'{UNIT}.{suffix}')
    print('Lavender automatic switching disabled.')

def status():
    store = current_store()
    print('GNOME Shell package:',store.name)
    print('Local time:',dt.datetime.now().astimezone().isoformat(timespec='minutes'))
    if not store.exists():
        print('No theme bundle for this installed GNOME version. Run install.')
        return
    expected = read_record(store)
    actual = file_hash(LIVE)
    selected = next((k for k,v in expected.items() if v==actual),'unrecognized')
    print('Selected resource:', selected)
    print('Expected by clock:',local_mode())
    print('Verified backup:', store / 'original.gresource')
    result = subprocess.run(['/usr/bin/systemctl','is-enabled',f'{UNIT}.timer'],capture_output=True,text=True)
    print('Timer:',result.stdout.strip() or 'not installed')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['install','upgrade','panel','quick-settings','calendar','rollback','day','night','auto','enable-auto','disable-auto','status','restore'])
    parser.add_argument('--day-image',type=Path,default=DAY)
    parser.add_argument('--night-image',type=Path,default=NIGHT)
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error('Run with sudo on your CachyOS PC.')
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid != 0 or stat.S_IMODE(STATE.stat().st_mode) & 0o022:
        parser.error('Unsafe state directory; refusing to proceed.')
    # Stop scheduled activity before acquiring the theme lock to avoid
    # waiting on a service that itself is waiting for that lock.
    if args.action in ('restore','disable-auto'):
        disable_auto()
        if args.action == 'disable-auto':
            return
    with (STATE/'manager.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if args.action == 'install':
            install(args.day_image,args.night_image)
        elif args.action == 'upgrade':
            upgrade(args.day_image,args.night_image)
        elif args.action == 'panel':
            panel_refresh()
        elif args.action == 'quick-settings':
            quick_settings_refresh()
        elif args.action == 'calendar':
            calendar_refresh()
        elif args.action == 'rollback':
            rollback()
        elif args.action in ('day','night','auto'):
            apply(current_store(), local_mode() if args.action=='auto' else args.action)
        elif args.action=='enable-auto':
            enable_auto()
        elif args.action=='status':
            status()
        elif args.action=='restore':
            store=current_store()
            if not store.exists():
                print('No backup for this GNOME version; no old resource has been restored.')
            else:
                apply(store,'original')
                print('Original theme restored. Log out or reboot after saving your work.')

if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError) as err:
        print(f'Stopped safely: {err}',file=sys.stderr)
        sys.exit(1)
