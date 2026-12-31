import json
import shutil
import subprocess
import tempfile
from pathlib import Path

cols, rows = shutil.get_terminal_size((120, 30))
home = Path.home()

accent = "38;2;199;194;217"
muted = "38;2;140;140;140"

wide = cols >= 104 and rows >= 17
full = wide and rows >= 23

# Automatically fit the image
import struct
import fcntl
import termios

image_path = home / ".config/fastfetch/logo-trimmed.png"

# Read the real image aspect ratio
with image_path.open("rb") as f:
    image_width, image_height = struct.unpack(">II", f.read(24)[16:24])

cell_ratio = 2.0

try:
    r, c, pw, ph = struct.unpack("HHHH", fcntl.ioctl(1, termios.TIOCGWINSZ, bytes(8)))
    if r and c and pw and ph:
        cell_ratio = (ph / r) / (pw / c)
except (OSError, struct.error):
    pass

aspect = (image_width / image_height) * cell_ratio

if wide:
    target = min(rows - 5, 20 if full else 10, max(5, round(rows * 0.25)))
    width = max(1, min(int(cols * 0.45), cols - 67, round(target * aspect)))
    height = max(1, min(target, round(width / aspect)))

    logo = {
        "type": "kitty-direct",
        "source": str(image_path),
        "width": width,
        "height": height,
        "padding": {"top": 1, "left": 2, "right": 1}
    }
elif cols >= 36 and rows >= 19:
    target = max(2, min(15, round(rows * 0.25), rows - 13))
    width = max(1, min(cols - 4, round(target * aspect)))
    height = max(1, round(width / aspect))
    logo = {
        "type": "kitty-direct",
        "source": str(image_path),
        "position": "top",
        "width": width,
        "height": height
    }
else:
    logo = {"type": "none"}


import os
import getpass
import socket

def gnome_setting(key):
    try:
        return subprocess.check_output(
            ["gsettings", "get",
             "org.gnome.desktop.interface", key],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=1
        ).strip().strip("'")
    except (OSError, subprocess.SubprocessError):
        return ""

scheme = gnome_setting("color-scheme")
gtk_theme = gnome_setting("gtk-theme")

dark = (
    scheme == "prefer-dark"
    or (scheme != "prefer-light"
        and "dark" in gtk_theme.lower())
    or not scheme
)

if dark:
    accent = "38;2;199;194;217"
    muted = "38;2;140;140;140"
    bright = "1;38;2;214;207;233"
else:
    accent = "38;2;98;91;116"
    muted = "38;2;103;99;111"
    bright = "1;38;2;81;75;99"

def custom(text, color="default"):
    return {
        "type": "custom",
        "format": text,
        "outputColor": color
    }

panel_cols = cols - (
    logo.get("width", 0) +
    logo.get("padding", {}).get("right", 0) +
    logo.get("padding", {}).get("left", 0)
    if wide else 0
)

def heading(name):
    return custom(
        "├── ◆ " + name + " " + "─" * max(8, min(32, panel_cols - 21)),
        bright
    )

def module(kind, label, fmt=None):
    m = {
        "type": kind,
        "key": "│  " + label,
        "keyWidth": min(15, max(10, panel_cols // 5)),
        "keyColor": "default"
    }
    if fmt:
        m["format"] = fmt
    return m

def meter(label, percentage):
    percentage = max(0, min(100, int(percentage)))
    bar_width = max(5, min(22, panel_cols // 5))
    filled = round(percentage / 100 * bar_width)
    bar = "━" * filled + "─" * (bar_width - filled)
    return custom(
        f"│  {label:<10} {bar}  {percentage:3}%", accent
    )

modules = [
    custom("╭── " + getpass.getuser().upper()
           + " @ " + socket.gethostname().upper(), bright),

    heading("SYSTEM"),
    module("os", "OS"),
    module("kernel", "Kernel"),
    module("uptime", "Uptime")
]

if full:
    modules += [
        module("wm", "Desktop"),

        custom("│  Shell       " +
               Path(os.environ.get("SHELL", "/bin/zsh")).name),

        module("packages", "Packages"),

        heading("HARDWARE"),
        module("cpu", "CPU", "{name}"),
        module("gpu", "GPU", "{name}")
    ]

modules.append(heading("RESOURCES"))

memory = {}
for line in Path("/proc/meminfo").read_text().splitlines():
    key, value = line.split(":", 1)
    memory[key] = int(value.split()[0])

ram = 100 * (
    memory["MemTotal"] - memory["MemAvailable"]
) / memory["MemTotal"]

disk = shutil.disk_usage("/")

modules += [
    meter("RAM", ram),
    meter("Storage", 100 * disk.used / disk.total)
]

for battery in Path("/sys/class/power_supply").glob("BAT*"):
    capacity = battery / "capacity"
    if capacity.exists():
        modules.append(
            meter("Battery", int(capacity.read_text()))
        )
        break

modules.append(
    custom("╰────────────────────────────────────", muted)
)

config = {
    "logo": logo,
    "display": {"separator": "  ", "color": {"output": "default"}},
    "modules": modules
}

with tempfile.NamedTemporaryFile(
    mode="w", suffix=".jsonc"
) as file:
    json.dump(config, file)
    file.flush()
    print(flush=True)
    subprocess.run(["fastfetch", "--config", file.name])
