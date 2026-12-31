#!/usr/bin/env python3
"""Add local theme files to Astra's Electron renderer archive, leaving other
file data and unpacked/native files intact. Linux only. No dependencies."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import sys

INDEX = "out/renderer/index.html"
BASE = "out/renderer/"
MARKER = "lavender-studio.css"

def read_header(f):
    fixed = f.read(8)
    if len(fixed) != 8:
        raise ValueError("Not a complete ASAR archive")
    payload, length = struct.unpack("<II", fixed)
    if payload != 4 or not 8 <= length <= 128*1024*1024:
        raise ValueError("Unsupported ASAR header")
    raw = f.read(length)
    if len(raw) != length:
        raise ValueError("Truncated ASAR header")
    payload_size, text_size = struct.unpack("<II", raw[:8])
    if payload_size != length - 4 or not 0 < text_size <= length - 8:
        raise ValueError("Malformed ASAR pickle")
    header = json.loads(raw[8:8+text_size])
    if not isinstance(header.get("files"), dict):
        raise ValueError("Missing ASAR file index")
    return header, 8 + length

def entry(header, name):
    current = header
    for part in name.split("/"):
        current = current["files"][part]
    return current

def member(f, start, total, info, cap=8*1024*1024):
    if info.get("unpacked") or "offset" not in info:
        raise ValueError("Required renderer file is not packed")
    off, size = int(info["offset"]), int(info["size"])
    if size < 0 or size > cap or off < 0 or start + off + size > total:
        raise ValueError("Invalid ASAR member")
    f.seek(start + off)
    data = f.read(size)
    if len(data) != size:
        raise ValueError("Truncated ASAR member")
    return data

def pack_header(header):
    raw = json.dumps(header, separators=(",",":"), ensure_ascii=False).encode("utf-8")
    payload = struct.pack("<I", len(raw)) + raw
    payload += b"\0" * ((-len(payload)) % 4)
    inner = struct.pack("<I", len(payload)) + payload
    return struct.pack("<II", 4, len(inner)) + inner

def info_for(data, offset, previous=None):
    result = dict(previous or {})
    result.update(size=len(data), offset=str(offset))
    if result.get("unpacked") or result.get("link"):
        raise ValueError("Cannot replace a linked/unpacked renderer file")
    old = result.get("integrity") or {}
    if old.get("algorithm", "SHA256") != "SHA256":
        raise ValueError("Unsupported ASAR integrity algorithm")
    block = int(old.get("blockSize", 4*1024*1024))
    if block <= 0:
        raise ValueError("Invalid ASAR block size")
    result["integrity"] = {
        "algorithm":"SHA256", "hash":hashlib.sha256(data).hexdigest(),
        "blockSize":block,
        "blocks":[hashlib.sha256(data[i:i+block]).hexdigest()
                  for i in range(0,len(data),block)]
    }
    return result

def patch(source, output, theme):
    if source.resolve() == output.resolve():
        raise ValueError("Output must be a separate file")
    css = (theme/"lavender.css").read_bytes()
    art = (theme/"wallpaper.png").read_bytes()
    script = (theme/"theme-sync.js").read_bytes()
    if not art.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Wallpaper must be a PNG")
    total = source.stat().st_size
    with source.open("rb") as f:
        header, start = read_header(f)
        package = json.loads(member(f,start,total,entry(header,"package.json")))
        if package.get("name","").lower() != "astra":
            raise ValueError("Archive is not the supported Astra application")
        html_entry = entry(header, INDEX)
        html = member(f,start,total,html_entry).decode("utf-8")
        if MARKER in html:
            raise ValueError("Lavender theme is already installed; restore before reapplying")
        folder = entry(header, "out/renderer")["files"]
        for name in (MARKER,"lavender-wallpaper.png","lavender-theme-sync.js"):
            if name in folder:
                raise ValueError("Theme filename already exists; archive left unchanged")
        html, count = re.subn(r"</head\s*>",
            '<link rel="stylesheet" href="./lavender-studio.css">\n<script defer src="./lavender-theme-sync.js"></script>\n</head>',
            html, flags=re.I)
        if count != 1:
            raise ValueError("Unexpected renderer HTML")
        html_bytes = html.encode("utf-8")
        cursor = total-start
        folder["index.html"] = info_for(html_bytes, cursor, html_entry)
        cursor += len(html_bytes)
        folder[MARKER] = info_for(css,cursor)
        cursor += len(css)
        folder["lavender-wallpaper.png"] = info_for(art,cursor)
        cursor += len(art)
        folder["lavender-theme-sync.js"] = info_for(script,cursor)
        with output.open("xb") as out:
            out.write(pack_header(header))
            f.seek(start)
            shutil.copyfileobj(f,out,1024*1024)
            for data in (html_bytes,css,art,script):
                out.write(data)
    try:
        with output.open("rb") as f:
            new_header,new_start=read_header(f)
            new_total=output.stat().st_size
            for name,expected in ((INDEX,html_bytes),(BASE+MARKER,css),(BASE+"lavender-wallpaper.png",art),(BASE+"lavender-theme-sync.js",script)):
                actual=member(f,new_start,new_total,entry(new_header,name))
                if actual!=expected:
                    raise ValueError("Output validation failed")
    except Exception:
        output.unlink(missing_ok=True)
        raise
    print("Patched renderer archive validated successfully.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    try:
        patch(args.source,args.output,Path(__file__).resolve().parent)
    except (OSError,ValueError,KeyError,TypeError,struct.error) as e:
        print(f"Cannot patch Astra: {e}",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
