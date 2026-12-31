#!/usr/bin/env python3
"""Live Smoky Lavender dashboard for a local Kitty terminal on Linux.
Run: python3 lavender-live.py
Keys: q / Ctrl+C exit, i toggle artwork, r redraw.
No administrator privileges or third-party Python packages required.
"""
import argparse
import base64
import fcntl
import getpass
import os
from pathlib import Path
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import termios
import time
import tty

ESC = "\033"
CSI = ESC + "["
RESET = CSI + "0m"

NIGHT_PALETTE = {
    "accent": "199;194;217",
    "soft": "190;185;209",
    "muted": "180;176;190",
    "text": "238;234;243",
    "dim": "115;112;126",
    "fill": "124;120;140",
    "empty": "85;81;94",
    "hot": "232;161;143",
}

DAY_PALETTE = {
    "accent": "81;75;99",
    "soft": "85;80;98",
    "muted": "103;99;111",
    "text": "56;56;56",
    "dim": "115;111;126",
    "fill": "124;120;140",
    "empty": "175;170;184",
    "hot": "153;53;66",
}

PALETTE = NIGHT_PALETTE.copy()

def gnome_palette():
    def setting(key):
        try:
            return subprocess.check_output(
                ["gsettings", "get",
                 "org.gnome.desktop.interface", key],
                stderr=subprocess.DEVNULL,
                text=True, timeout=1
            ).strip().strip("'")
        except (OSError, subprocess.SubprocessError):
            return ""

    scheme = setting("color-scheme")

    if scheme == "prefer-dark":
        return NIGHT_PALETTE
    if scheme == "prefer-light":
        return DAY_PALETTE

    theme = setting("gtk-theme").lower()
    if not scheme or "dark" in theme:
        return NIGHT_PALETTE
    return DAY_PALETTE

def terminal_palette(fd):
    write(ESC + "]11;?" + ESC + "\\")

    pattern = re.compile(
        rb"\x1b\]11;rgb:([0-9a-fA-F]{1,4})/"
        rb"([0-9a-fA-F]{1,4})/"
        rb"([0-9a-fA-F]{1,4})(?:\x07|\x1b\\)"
    )

    data = b""
    deadline = time.monotonic() + 0.20

    while time.monotonic() < deadline:
        remaining = max(0, deadline - time.monotonic())
        if not select.select([fd], [], [], remaining)[0]:
            break

        data += os.read(fd, 256)
        match = pattern.search(data)

        if match:
            rgb = [
                int(x, 16) / (16**len(x) - 1)
                for x in match.groups()
            ]
            brightness = sum(
                v*w for v, w in zip(
                    rgb, (.2126, .7152, .0722)
                )
            )
            theme = (
                DAY_PALETTE if brightness >= .55
                else NIGHT_PALETTE
            )
            keys = data[:match.start()] + data[match.end():]
            return theme, keys

    return gnome_palette(), data

IMAGE_ID = (os.getpid() % 2147483646) + 1
CONFIG = Path.home() / ".config/fastfetch"

def read(path, default=""):
    try:
        return Path(path).read_text().strip()
    except (OSError, UnicodeError):
        return default

def safe(text):
    return "".join(c if c.isprintable() else " " for c in str(text))

def pct(value):
    return max(0, min(100, int(round(value))))

def gib(n):
    return f"{n / 1073741824:.1f}"

def clock_duration(seconds):
    sec = int(max(0, seconds))
    d, sec = divmod(sec, 86400)
    h, sec = divmod(sec, 3600)
    m = sec // 60
    return (f"{d}d " if d else "") + f"{h}h {m:02d}m"

def rate(n):
    n = max(0, n)
    if n >= 1048576:
        return f"{n/1048576:.1f} MiB/s"
    return f"{n/1024:.0f} KiB/s"

def pci_gpus():
    try:
        result = subprocess.run(["lspci", "-nn"], capture_output=True,
                                text=True, timeout=2, check=False)
        matches = []
        for line in result.stdout.splitlines():
            if re.search(r"VGA compatible controller|3D controller|Display controller", line, re.I):
                name = re.split(r"(?:VGA compatible controller|3D controller|Display controller)(?: \[[^\]]+\])?:\s*", line, maxsplit=1, flags=re.I)[-1]
                name = re.sub(r"\s*\[[0-9a-fA-F]{4}:[0-9a-fA-F]{4}\]", "", name)
                name = re.sub(r"\s*\(rev [^)]+\)$", "", name)
                # Marketing name is often the last non-ID bracketed segment.
                bracket = re.findall(r"\[([^\]]+)\]", name)
                if bracket:
                    vendor = "NVIDIA " if "NVIDIA" in name else ("Intel " if "Intel" in name else "")
                    name = vendor + bracket[-1]
                matches.append(name.strip())
        return matches
    except (OSError, subprocess.TimeoutExpired):
        return []

def static_details():
    osrel = {}
    for line in read("/etc/os-release").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            osrel[k] = v.strip('"')
    cpuinfo = read("/proc/cpuinfo")
    model = next((l.split(":", 1)[1].strip() for l in cpuinfo.splitlines()
                  if l.startswith("model name") and ":" in l), "Unknown CPU")
    model = model.replace("12th Gen ", "").replace("(R)", "").replace("(TM)", "")
    model = re.sub(r"\s+", " ", model).strip()
    model = re.sub(r"\s+CPU(?:\s+@.*)?$", "", model)
    try:
        packages = sum(p.is_dir() for p in Path("/var/lib/pacman/local").iterdir())
    except OSError:
        packages = None
    host = read("/sys/class/dmi/id/product_name", "Linux PC")
    return {
        "os": osrel.get("PRETTY_NAME", osrel.get("NAME", "Linux")),
        "kernel": os.uname().release, "host": host,
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP", os.environ.get("DESKTOP_SESSION", "Unknown")),
        "session": os.environ.get("XDG_SESSION_TYPE", ""),
        "shell": Path(os.environ.get("SHELL", "/bin/zsh")).name,
        "cpu": model, "cores": os.cpu_count(), "gpus": pci_gpus(),
        "packages": packages, "userhost": f"{getpass.getuser()}@{socket.gethostname()}",
    }

def cpu_counters():
    try:
        fields = [int(x) for x in read("/proc/stat").splitlines()[0].split()[1:9]]
        return sum(fields), fields[3] + fields[4]
    except (IndexError, ValueError):
        return (0, 0)

def net_counters():
    rx = tx = 0
    for line in read("/proc/net/dev").splitlines()[2:]:
        if ":" not in line:
            continue
        iface, data = line.split(":", 1)
        if iface.strip() == "lo":
            continue
        cols = data.split()
        try:
            rx += int(cols[0])
            tx += int(cols[8])
        except (IndexError, ValueError):
            pass
    return rx, tx

def cpu_temp():
    for hw in Path("/sys/class/hwmon").glob("hwmon*"):
        if read(hw / "name") not in {"coretemp", "k10temp", "zenpower", "cpu_thermal"}:
            continue
        values = []
        for sensor in hw.glob("temp*_input"):
            try:
                val = int(read(sensor)) / 1000
                if 0 < val < 150:
                    values.append(val)
            except ValueError:
                continue
        if values:
            return max(values)
    return None

class Sampler:
    def __init__(self):
        self.cpu = cpu_counters()
        self.net = net_counters()
        self.when = time.monotonic()

    def sample(self):
        now = time.monotonic()
        elapsed = max(now - self.when, 0.05)
        ct, ci = cpu_counters()
        dt, di = ct - self.cpu[0], ci - self.cpu[1]
        cpu = pct(100 * (dt-di) / dt) if dt > 0 else 0
        nr, nt = net_counters()
        down = max(0, nr-self.net[0]) / elapsed
        up = max(0, nt-self.net[1]) / elapsed
        self.cpu, self.net, self.when = (ct, ci), (nr, nt), now
        mem = {}
        for line in read("/proc/meminfo").splitlines():
            try:
                k, v = line.split(":", 1)
                mem[k] = int(v.split()[0])*1024
            except (ValueError, IndexError):
                pass
        total = mem.get("MemTotal", 0)
        used = max(0, total-mem.get("MemAvailable", mem.get("MemFree", 0)))
        st = mem.get("SwapTotal", 0)
        su = max(0, st-mem.get("SwapFree", 0))
        disk = shutil.disk_usage("/")
        battery = None
        for bat in sorted(Path("/sys/class/power_supply").glob("BAT*")):
            try:
                battery = (pct(int(read(bat/"capacity"))), read(bat/"status"))
                break
            except ValueError:
                continue
        try:
            uptime = float(read("/proc/uptime", "0").split()[0])
        except (ValueError, IndexError):
            uptime = 0
        return {
            "cpu_pct": cpu, "temp": cpu_temp(), "load": os.getloadavg()[0],
            "mem_pct": pct(100*used/total) if total else 0,
            "mem_detail": f"{gib(used)}/{gib(total)} GiB" if total else "Unavailable",
            "swap_pct": pct(100*su/st) if st else None,
            "swap_detail": f"{gib(su)}/{gib(st)} GiB" if st else "",
            "disk_pct": pct(100*disk.used/disk.total),
            "disk_detail": f"{gib(disk.used)}/{gib(disk.total)} GiB",
            "battery": battery, "uptime": clock_duration(uptime),
            "down": rate(down), "up": rate(up),
        }

def image_info(path):
    try:
        with path.open("rb") as f:
            data = f.read(24)
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", data[16:24])
            if w and h:
                return (w,h)
    except (OSError, struct.error):
        pass
    return None

def terminal_geometry():
    try:
        rows, cols, pxw, pxh = struct.unpack("HHHH", fcntl.ioctl(
            sys.stdout.fileno(), termios.TIOCGWINSZ, b"\0"*8))
        if cols and rows:
            return cols, rows, pxw, pxh
    except (OSError, ValueError):
        pass
    size = shutil.get_terminal_size((120,30))
    return size.columns, size.lines, 0,0

def fit_image(rect, image_size, ratio):
    x,y,w,h = rect
    # ratio is height / width of one character cell in pixels
    if not image_size or min(w,h)<1:
        return None
    aspect = image_size[0]/image_size[1]*ratio
    nw = min(w, max(1,round(h*aspect)))
    nh = min(h, max(1,round(nw/aspect)))
    return (x+(w-nw)//2, y+(h-nh)//2, nw, nh)

class Canvas:
    def __init__(self, w, h):
        self.w, self.h = max(1,w), max(1,h)
        self.cells = [[(" ", "text") for _ in range(self.w)] for _ in range(self.h)]

    def put(self, x,y,text,color="text",limit=None):
        if not 0<=y<self.h:
            return
        text = safe(text)
        if limit is not None:
            text = text[:max(0,limit)]
        for i,ch in enumerate(text):
            if 0<=x+i<self.w:
                self.cells[y][x+i] = (ch,color)

    def rule(self,x,y,w,color="dim"):
        self.put(x,y,"─"*max(w,0),color)

    def frame(self,x,y,w,h):
        if min(w,h)<2:
            return
        self.put(x,y,"╭"+"─"*(w-2)+"╮","dim")
        self.put(x,y+h-1,"╰"+"─"*(w-2)+"╯","dim")
        for yy in range(y+1,y+h-1):
            self.put(x,yy,"│","dim")
            self.put(x+w-1,yy,"│","dim")

    def label(self,x,y,w,label,value):
        key_width = min(10,max(5,w//4))
        self.put(x,y,label.ljust(key_width),"soft",key_width)
        self.put(x+key_width+1,y,value,"text",w-key_width-1)

    def meter(self,x,y,w,label,value,detail=""):
        keyw = 8 if w>=40 else (6 if w>=24 else 4)
        key = ("Disk" if label=="Storage" and keyw<7 else label)[:keyw]
        barw = min(18,max(3,(w-keyw-7)//2 if w>=40 else w-keyw-7))
        if w<keyw+barw+6:
            self.label(x,y,w,key,f"{value}%")
            return
        self.put(x,y,key.ljust(keyw),"soft")
        bx=x+keyw+1
        filled=round(barw*value/100)
        self.put(bx,y,"━"*filled,"hot" if label=="CPU" and value>=90 else "accent")
        self.put(bx+filled,y,"─"*(barw-filled),"empty")
        xx=bx+barw+1
        self.put(xx,y,f"{value:3d}%","text")
        if detail:
            self.put(xx+5,y,detail,"muted",x+w-xx-5)

    def plain(self):
        return "\n".join("".join(c for c,_ in line) for line in self.cells)

    def ansi(self,skip=None):
        out=[]
        for y,row in enumerate(self.cells):
            ranges=[(0,self.w)]
            if skip:
                x,sy,w,h=skip
                if sy<=y<sy+h:
                    ranges=[(0,x),(x+w,self.w)]
            for a,b in ranges:
                if a>=b:
                    continue
                out.append(f"{CSI}{y+1};{a+1}H")
                last=None
                for ch,color in row[a:b]:
                    if color!=last:
                        out.append(f"{CSI}38;2;{PALETTE[color]}m")
                        last=color
                    out.append(ch)
        out.append(RESET)
        return "".join(out)

def make_layout(cols,rows,pxw,pxh,show_image,ims,static,dynamic,preview=False):
    # Keep the rightmost physical cell unused to avoid scroll/wrap.
    w=max(1,cols-1); h=max(1,rows)
    c=Canvas(w,h)
    if w<18 or h<6:
        c.put(0,0,"Lavender Live","accent",w)
        c.put(0,1,"Resize or q","muted",w)
        return c,None
    left=1 if w>24 else 0
    span=w-left*2
    title="LAVENDER  /  LIVE"
    c.put(left,0,title,"accent",span)
    tim=time.strftime("%H:%M:%S")
    if span>len(title)+len(tim)+2:
        c.put(w-left-len(tim),0,tim,"muted")
    userhost=static["userhost"]
    if span>len(title)+len(tim)+len(userhost)+8:
        c.put(max(left+len(title)+3,(w-len(userhost))//2),0,userhost,"soft")
    c.rule(left,1,span)
    bottom=h-1
    footer="q Exit   i Artwork   r Redraw     •  Live"
    c.put(left,bottom,footer,"muted",span)
    top=3 if h>=16 else 2
    available=bottom-top
    art=None
    panel=(left,top,span,available)
    # Wide artwork and data, portrait/top art only when height allows.
    if show_image and ims and w>=72 and available>=8:
        aw=min(int(span*.44),span-48)
        if aw>=20:
            art=(left,top,aw,available)
            panel=(left+aw+2,top,span-aw-2,available)
    elif show_image and ims and w>=32 and available>=12:
        ah=min(8,max(4,available//3))
        art=(left,top,span,ah)
        panel=(left,top+ah+1,span,available-ah-1)
    image=None
    if art:
        ax,ay,aw,ah=art
        c.frame(ax,ay,aw,ah)
        cellratio=(pxh/rows)/(pxw/cols) if pxw and pxh and cols and rows else 2.0
        image=fit_image((ax+1,ay+1,aw-2,ah-2),ims,cellratio)
        if preview and image:
            xx,yy,ww,hh=image
            c.put(xx,yy+hh//2,"[ YOUR IMAGE ]","accent",ww)
    x,y,pw,ph=panel
    framed=ph>=5 and pw>=19
    if framed:
        c.frame(x,y,pw,ph)
        ix,iy,iw,ih=x+2,y+1,pw-4,ph-2
    else:
        ix,iy,iw,ih=x,y,pw,ph
    if ih<=0 or iw<=0:
        return c,image

    s=static; d=dynamic
    # Essential rows are always prioritized; optional detail rows fill the space.
    status = s["desktop"] + (f" / {s['session']}" if s["session"] else "")
    cpu_detail=f"load {d['load']:.2f}"
    if d["temp"] is not None:
        cpu_detail += f"  {d['temp']:.0f}°C"
    entries=[
        ("head","SYSTEM"),
        ("pair","OS",s["os"]),
        ("pair","Host",s["host"]),
        ("pair","Kernel",s["kernel"]),
        ("pair","Desktop",status),
        ("pair","Shell",s["shell"]),
        ("pair","Uptime",d["uptime"]),
        ("pair","Packages",str(s["packages"]) if s["packages"] is not None else "Unavailable"),
        ("head","HARDWARE"),
        ("pair","CPU",s["cpu"]+ (f" / {s['cores']} threads" if s["cores"] else "")),
    ]
    for idx,gpu in enumerate(s["gpus"][:2]):
        entries.append(("pair",f"GPU {idx+1}",gpu))
    entries += [
        ("head","RESOURCES"),
        ("meter","CPU",d["cpu_pct"],cpu_detail),
        ("meter","RAM",d["mem_pct"],d["mem_detail"]),
        ("meter","Storage",d["disk_pct"],d["disk_detail"]),
    ]
    if d["swap_pct"] is not None:
        entries.append(("meter","Swap",d["swap_pct"],d["swap_detail"]))
    if d["battery"] is not None:
        entries.append(("meter","Battery",d["battery"][0],d["battery"][1]))
    entries.append(("pair","Network",f"↓ {d['down']}  ↑ {d['up']}"))
    # Remove lower-priority metadata first so the resource bars remain visible.
    for label in ("Packages","Host","Desktop","Shell","Swap","GPU 2","Kernel","Network","GPU 1","Uptime","HARDWARE","CPU"):
        if len(entries)<=ih:
            break
        for i,e in enumerate(entries):
            if e[1]==label and e[0]!="meter":
                entries.pop(i);break
            if e[1]==label and label=="Swap":
                entries.pop(i);break
    if len(entries)>ih:
        for label in ("SYSTEM","OS","RESOURCES","Battery","Storage"):
            if len(entries)<=ih:
                break
            for i,e in enumerate(entries):
                if e[1]==label:
                    entries.pop(i);break
    if len(entries)>ih:
        entries=entries[-ih:]
    for i,e in enumerate(entries):
        yy=iy+i
        if e[0]=="head":
            heading=e[1]
            c.put(ix,yy,heading,"accent",iw)
            if iw>len(heading)+2:
                c.rule(ix+len(heading)+1,yy,iw-len(heading)-1)
        elif e[0]=="pair":
            c.label(ix,yy,iw,e[1],e[2])
        else:
            c.meter(ix,yy,iw,e[1],e[2],e[3])
    return c,image

def write(text):
    sys.stdout.write(text);sys.stdout.flush()

def delete_image():
    write(f"{ESC}_Ga=d,d=I,i={IMAGE_ID},q=2;{ESC}\\")

def place_image(path,rect):
    x,y,w,h=rect
    payload=base64.b64encode(os.fsencode(str(path.resolve()))).decode("ascii")
    # Local PNG file transport, suppress responses, keep cursor stationary.
    write(f"{CSI}{y+1};{x+1}H{ESC}_Ga=T,t=f,f=100,i={IMAGE_ID},c={w},r={h},C=1,q=2;{payload}{ESC}\\")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image",type=Path,default=CONFIG/"logo-fixed.png")
    parser.add_argument("--no-image",action="store_true")
    parser.add_argument("--preview",metavar="COLSxROWS",help="Plain-text sample of chosen geometry")
    parser.add_argument("--interval",type=float,default=1.0,help="Refresh interval, minimum 0.25 sec")
    args=parser.parse_args()
    static=static_details()
    sampler=Sampler()
    ims=image_info(args.image)
    if args.preview:
        try:
            cols,rows=map(int,args.preview.lower().split("x"))
            if not 1<=cols<=300 or not 1<=rows<=150:
                raise ValueError
        except ValueError:
            parser.error("Preview expects COLSxROWS (e.g. 120x32)")
        canvas,_=make_layout(cols,rows,0,0,not args.no_image,ims or (16,9),static,sampler.sample(),True)
        print(canvas.plain())
        return
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.error("Run in an interactive Kitty window, or use --preview 120x32.")
    if not args.no_image and ims is None:
        print(f"Note: {args.image} is not a readable PNG; continuing without artwork.",file=sys.stderr)
        time.sleep(1)
    kitty = "kitty" in os.environ.get("TERM","").lower() or bool(os.environ.get("KITTY_WINDOW_ID"))
    show_image=kitty and not args.no_image and ims is not None
    fd=sys.stdin.fileno()
    old=termios.tcgetattr(fd)
    resize=True
    running=True
    last_geometry=None
    next_update=0.0
    next_theme_check=0.0
    queued_keys=b""
    dynamic=sampler.sample()

    def stop(*_):
        nonlocal running
        running=False
    def resized(*_):
        nonlocal resize
        resize=True
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    signal.signal(signal.SIGWINCH,resized)
    artwork=None
    try:
        tty.setcbreak(fd)
        write(f"{CSI}?1049h{CSI}?25l{CSI}2J{CSI}H")
        while running:
            now=time.monotonic()

            if now >= next_theme_check:
                theme, pending = terminal_palette(fd)
                queued_keys += pending

                if PALETTE != theme:
                    PALETTE.update(theme)
                    resize=True

                next_theme_check=now+2.0

            geo=terminal_geometry()
            if now>=next_update:
                dynamic=sampler.sample()
                next_update=now+max(.25,args.interval)
                redraw=True
            else:
                redraw=False
            changed=resize or geo!=last_geometry
            if changed or redraw:
                canvas,new_art=make_layout(*geo,show_image,ims,static,dynamic)
                if changed or new_art!=artwork:
                    if artwork:
                        delete_image()
                    write(f"{CSI}2J{CSI}H"+canvas.ansi())
                    if new_art:
                        place_image(args.image,new_art)
                    artwork=new_art
                else:
                    write(canvas.ansi(skip=artwork))
                last_geometry=geo
                resize=False
            if queued_keys or select.select([fd],[],[],.12)[0]:
                key=queued_keys or os.read(fd,64)
                queued_keys=b
                if b"q" in key.lower() or b"\x1b[113u" in key or b"\x1b[99;5u" in key or not key:
                    break
                if (b"i" in key.lower() or b"\x1b[105u" in key) and kitty and ims:
                    show_image=not show_image
                    resize=True
                if b"r" in key.lower() or b"\x1b[114u" in key:
                    resize=True
    finally:
        if artwork:
            delete_image()
        write(f"{RESET}{CSI}?25h{CSI}?1049l")
        termios.tcsetattr(fd,termios.TCSADRAIN,old)

if __name__=="__main__":
    main()
