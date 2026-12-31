#!/usr/bin/env python3
"""Build a separate, palette-adapted WhiteSur icon theme."""
from pathlib import Path
import shutil, re, colorsys, subprocess, tempfile, os
root=Path.home()/'.local/share/icons'
src=root/'WhiteSur'
dst=root/'Smoky-Lavender'
if not (src/'index.theme').is_file(): raise SystemExit('WhiteSur base missing')
def recolor(m):
    s=m.group(1)
    if len(s)==3: s=''.join(c*2 for c in s)
    r,g,b=(int(s[i:i+2],16)/255 for i in (0,2,4))
    h,l,v=colorsys.rgb_to_hls(r,g,b)
    if v<.10: return m.group(0)
    # Preserve red/amber/green semantic colors; adapt blues and purples.
    if not .46<=h<=.83: return m.group(0)
    rgb=colorsys.hls_to_rgb(.70,l,min(.23,v*.52))
    return '#'+''.join(f'{round(c*255):02x}' for c in rgb)
with tempfile.TemporaryDirectory(dir=root,prefix='.lavender-build-') as tmp:
    stage=Path(tmp)/dst.name
    shutil.copytree(src,stage,symlinks=True,ignore=shutil.ignore_patterns('icon-theme.cache'))
    count=0
    for p in stage.rglob('*.svg'):
        if p.is_symlink() or 'symbolic' in str(p.relative_to(stage)): continue
        data=p.read_text(errors='strict')
        new=re.sub(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])',recolor,data)
        if new!=data: p.write_text(new);count+=1
    idx=stage/'index.theme'
    idx.write_text(idx.read_text().replace('Name=WhiteSur','Name=Smoky Lavender').replace('Inherits=hicolor,breeze','Inherits=WhiteSur,Adwaita,hicolor,breeze'))
    if shutil.which('gtk-update-icon-cache'): subprocess.run(['gtk-update-icon-cache','-f','-t',str(stage)],check=True)
    backup=root/'.Smoky-Lavender.previous'
    if backup.exists(): shutil.rmtree(backup)
    if dst.exists(): dst.rename(backup)
    stage.rename(dst)
    print(f'Adapted {count} SVG files; installed {dst}')
