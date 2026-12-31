#!/usr/bin/env python3
"""Apply only Chrome's native theme preferences while the browser is closed."""
import datetime,json,os,subprocess,shutil,tempfile
from pathlib import Path
home=Path.home()
for binary,base in [('google-chrome-stable','google-chrome'),('chromium','chromium')]:
 if not shutil.which(binary):continue
 if any(subprocess.run(['pgrep','-x',name],capture_output=True).returncode==0 for name in ('chrome','chromium','google-chrome')):
  print('Close Chrome/Chromium then run ~/.local/bin/lavender-chrome-theme.');continue
 p=home/'.config'/base/'Default/Preferences'
 if p.is_symlink():print('Unsafe preference symlink; skipped.');continue
 if p.exists():
  try:raw=p.read_bytes();d=json.loads(raw)
  except (OSError,ValueError):print('Invalid Chrome preference file; skipped.');continue
 else:raw=None;d={}
 ext=d.setdefault('extensions',{}).setdefault('theme',{})
 if ext.get('id','') not in ('','user_color_theme_id'):
  print('Existing Chrome theme extension retained. Reset it before applying Lavender.');continue
 sec=p.parent/'Secure Preferences'
 if sec.is_file():
  try:
   s=json.loads(sec.read_text())
   if 'theme' in s.get('extensions',{}) or 'theme' in s.get('browser',{}):print('Protected Chrome theme fields; skipped.');continue
  except (OSError,ValueError):continue
 ext.update({'id':'user_color_theme_id','system_theme':0});ext.pop('pack',None)
 theme=d.setdefault('browser',{}).setdefault('theme',{})
 theme.update({'user_color2':0xFF7C788C-(1<<32),'color_variant2':1,'color_scheme2':0,'is_grayscale2':False})
 p.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile('w',dir=p.parent,delete=False) as f:
  t=Path(f.name);json.dump(d,f,separators=(',',':'));f.flush();os.fsync(f.fileno())
 try:
  if any(subprocess.run(['pgrep','-x',name],capture_output=True).returncode==0 for name in ('chrome','chromium','google-chrome')) or (raw is not None and (not p.exists() or p.read_bytes()!=raw)) or (raw is None and p.exists()):
   print('Browser or preferences changed; no change made.');continue
  if raw is not None:
   backup=home/'.local/state/lavender-chrome'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
   backup.mkdir(parents=True,mode=0o700);b=backup/'Preferences';b.write_bytes(raw);b.chmod(0o600)
  t.chmod(0o600);t.replace(p);print('Applied native Smoky Lavender Chrome/Chromium color and system appearance.')
 finally:t.unlink(missing_ok=True)
