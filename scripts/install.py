#!/usr/bin/env python3
"""Restore only exported appearance files. Never copy accounts, projects or caches."""
import argparse,datetime,json,os,re,shutil,subprocess,sys,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
HOME=Path.home()
BACKUP=None
def run(*args,check=False,**kw):return subprocess.run([str(a) for a in args],check=check,**kw)
def out(*args):
 r=run(*args,capture_output=True,text=True);return r.stdout.strip() if r.returncode==0 else ''
def say(s):print(s,flush=True)
def load(p):return json.loads((ROOT/p).read_text())
def put(src,dest,template=False):
 src=Path(src);dest=Path(dest)
 if not dest.is_relative_to(HOME) or not dest.parent.resolve().is_relative_to(HOME.resolve()):raise RuntimeError('Unsafe destination: '+str(dest))
 dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists() or dest.is_symlink():
  b=BACKUP/'files'/dest.relative_to(HOME);b.parent.mkdir(parents=True,exist_ok=True)
  if not b.exists() and not b.is_symlink():
   if dest.is_dir() and not dest.is_symlink():shutil.copytree(dest,b,symlinks=True)
   else:shutil.copy2(dest,b,follow_symlinks=False)
 with tempfile.TemporaryDirectory(prefix='.lavender-stage-',dir=dest.parent) as td:
  stage=Path(td)/'new';old=Path(td)/'old'
  if src.is_dir():shutil.copytree(src,stage,symlinks=True)
  elif template:
   stage.write_text(src.read_text().replace('@HOME@',str(HOME)));stage.chmod(src.stat().st_mode&0o777)
  else:shutil.copy2(src,stage)
  if dest.exists() or dest.is_symlink():os.replace(dest,old)
  try:os.replace(stage,dest)
  except OSError:
   if old.exists() or old.is_symlink():os.replace(old,dest)
   raise
 return dest
def cp(src,rel,template=False):return put(ROOT/src,HOME/rel,template)
def files(src,dest,templates=False):
 for p in sorted(src.iterdir()):put(p,dest/p.name,templates and p.is_file())
def write(rel,text,mode=0o644):
 with tempfile.TemporaryDirectory() as td:
  p=Path(td)/'source';p.write_text(text);p.chmod(mode);return put(p,HOME/rel)
def shell_ok():
 m=re.search(r'(\d+)\.',out('gnome-shell','--version'));return bool(m and int(m.group(1))==51)
def apply_settings(compatible):
 old={}
 for k,v in load('config/gnome/appearance.json').items():
  if not compatible and k.startswith('/org/gnome/shell/extensions/'):continue
  old[k]=out('dconf','read',k)
  if run('dconf','write',k,v).returncode:say('Could not set '+k)
 for k,n in [('picture-uri','Lisa-Day.png'),('picture-uri-dark','Lisa-Night.png')]:
  path='/org/gnome/desktop/background/'+k;old[path]=out('dconf','read',path)
  run('gsettings','set','org.gnome.desktop.background',k,(HOME/'Pictures/Wallpapers/Smoky-Lavender'/n).as_uri(),check=True)
 (BACKUP/'dconf-before.json').write_text(json.dumps(old,indent=2)+'\n')
def extensions(compatible):
 if not compatible:say('GNOME Shell is not 51; custom shell/extensions skipped to avoid incompatibility.');return
 from gi.repository import Gio
 choices=[]
 for uuid in load('config/gnome/extensions.json'):
  src=ROOT/'extensions'/uuid;meta=json.loads((src/'metadata.json').read_text())
  if '51' not in [str(x).split('.')[0] for x in meta.get('shell-version',[])]:say('Skip incompatible extension '+uuid);continue
  p=put(src,HOME/'.local/share/gnome-shell/extensions'/uuid)
  if (p/'schemas').is_dir():run('glib-compile-schemas',p/'schemas',check=True)
  choices.append(uuid)
 s=Gio.Settings.new('org.gnome.shell')
 (BACKUP/'extensions-before.json').write_text(json.dumps({'enabled':list(s.get_strv('enabled-extensions')),'disabled':list(s.get_strv('disabled-extensions'))},indent=2))
 s.set_strv('enabled-extensions',list(dict.fromkeys(list(s.get_strv('enabled-extensions'))+choices)))
 s.set_strv('disabled-extensions',[u for u in s.get_strv('disabled-extensions') if u not in choices]);Gio.Settings.sync()
 say('Compatible extensions enabled for next login.')
def gtk4_valid():
 code="""import gi,sys
gi.require_version('Gtk','4.0')
from gi.repository import Gtk
Gtk.init()
p=Gtk.CssProvider();errors=[]
p.connect('parsing-error',lambda p,s,e:errors.append(str(e)))
p.load_from_path(sys.argv[1])
for e in errors[:5]:print(e)
sys.exit(bool(errors))
"""
 return run(sys.executable,'-c',code,ROOT/'config/gtk-4.0/gtk.css').returncode==0
def core(compatible):
 for p in sorted((ROOT/'assets/themes').iterdir()):put(p,HOME/'.themes'/p.name)
 with tempfile.TemporaryDirectory(prefix='lavender-icons-') as td:
  for ar in sorted((ROOT/'assets/icons').glob('*.tar.gz')):
   with tarfile.open(ar) as f:f.extractall(td,filter='data')
   theme=Path(td)/ar.name.removesuffix('.tar.gz')
   dest=put(theme,HOME/'.local/share/icons'/theme.name)
   if (dest/'index.theme').exists() and shutil.which('gtk-update-icon-cache'):run('gtk-update-icon-cache','-f','-t',dest,capture_output=True)
 run(sys.executable,ROOT/'scripts/build-lavender-icons.py',check=True)
 for n in ('Lisa-Day.png','Lisa-Night.png'):cp('assets/wallpapers/'+n,'Pictures/Wallpapers/Smoky-Lavender/'+n)
 if gtk4_valid():files(ROOT/'config/gtk-4.0',HOME/'.config/gtk-4.0')
 else:say('Saved GTK4 CSS incompatible; previous GTK4 settings retained.')
 if not (HOME/'.config/gtk-3.0/settings.ini').exists():write('.config/gtk-3.0/settings.ini','[Settings]\ngtk-icon-theme-name=Smoky-Lavender\ngtk-cursor-theme-name=capitaine-cursors-light\n')
 files(ROOT/'config/kitty',HOME/'.config/kitty',True)
 cp('config/gnome/xdg-terminals.list','.config/xdg-terminals.list')
 files(ROOT/'config/fastfetch',HOME/'.config/fastfetch',True)
 for n in ('Anime_Girl.jpg','logo-fixed.png','logo-trimmed.png'):cp('assets/wallpapers/'+n,'.config/fastfetch/'+n)
 apply_settings(compatible);extensions(compatible)
 for n in ('smoky-lavender-pearl.xml','smoky-lavender-midnight.xml'):cp('apps/text-editor/'+n,'.local/share/gtksourceview-5/styles/'+n)
def calculator():
 src=ROOT/'apps/calculator/lavender-calculator-x86_64'
 ldd=run('ldd',src,capture_output=True,text=True) if os.uname().machine=='x86_64' else None
 if ldd and ldd.returncode==0 and 'not found' not in ldd.stdout:put(src,HOME/'.local/bin/lavender-calculator')
 else:
  for n in ('calculator.py','engine.py','style.css'):cp('apps/calculator/'+n,'.local/share/lavender-calculator/'+n)
  write('.local/bin/lavender-calculator','#!/bin/sh\nexec python3 "$HOME/.local/share/lavender-calculator/calculator.py" "$@"\n',0o755)
  say('Rust binary incompatible: using included Python fallback.')
 for n in ('io.github.lavender.Calculator.desktop','org.gnome.Calculator.desktop'):cp('apps/calculator/'+n,'.local/share/applications/'+n,True)
def shortcut():
 from gi.repository import Gio
 schema='org.gnome.settings-daemon.plugins.media-keys'
 s=Gio.Settings.new(schema);path='/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/mission-center/'
 paths=list(s.get_strv('custom-keybindings'))
 for p in paths:
  x=Gio.Settings.new_with_path(schema+'.custom-keybinding',p)
  if p!=path and x.get_string('binding')=='<Control><Alt>Escape':say('Shortcut conflict, preserving existing binding.');return
 x=Gio.Settings.new_with_path(schema+'.custom-keybinding',path)
 x.set_string('name','Mission Center');x.set_string('command','missioncenter');x.set_string('binding','<Control><Alt>Escape')
 if path not in paths:s.set_strv('custom-keybindings',paths+[path])
 Gio.Settings.sync()
def vscode():
 put(ROOT/'config/vscode/extension',HOME/'.vscode/extensions/smokylavender.smoky-lavender-1.0.0')
 p=HOME/'.config/Code/User/settings.json'
 if p.exists():
  try:data=json.loads(p.read_text())
  except ValueError:say('VS Code uses JSONC or invalid settings; merge config/vscode/appearance.json manually.');return
 else:data={}
 data.update(load('config/vscode/appearance.json'));data['window.autoDetectColorScheme']=True
 data['workbench.colorTheme']='Smoky Lavender Night' if out('gsettings','get','org.gnome.desktop.interface','color-scheme')=="'prefer-dark'" else 'Smoky Lavender Day'
 write('.config/Code/User/settings.json',json.dumps(data,indent=4)+'\n',0o600)
def photo():
 import tomllib
 p=HOME/'.config/photocraft/config.toml'
 if not p.is_file():say('PhotoCraft: launch once, close, then rerun to merge appearance.');return
 if out('pgrep','-x','photocraft'):say('PhotoCraft is running; close it and rerun.');return
 old=p.read_text()
 try:tomllib.loads(old)
 except ValueError:say('PhotoCraft config invalid, skipping.');return
 m=re.search(r'(?ms)^\[interface\][ \t]*\n(.*?)(?=^\[|\Z)',old)
 if not m:say('PhotoCraft interface section missing; skipping.');return
 part=m.group(1)
 for k,v in load('config/photocraft/appearance.json').items():
  pat=r'(?m)^'+re.escape(k)+r'\s*=.*$';val=json.dumps(v,ensure_ascii=False)
  part=re.sub(pat,lambda _:k+' = '+val,part) if re.search(pat,part) else part.rstrip()+'\n'+k+' = '+val+'\n'
 merged=old[:m.start(1)]+part+old[m.end(1):];tomllib.loads(merged);write('.config/photocraft/config.toml',merged,0o600)
def apps():
 calculator()
 if shutil.which('missioncenter'):shortcut()
 vscode()
 put(ROOT/'apps/spotify/LavenderStudio',HOME/'.config/spicetify/Themes/LavenderStudio')
 if Path('/opt/astra/astra.AppImage').is_file():
  put(ROOT/'apps/astra/theme',HOME/'.local/share/astra-lavender-managed/theme')
  cp('apps/astra/Astra_Lavender_Icon.png','.local/share/astra-lavender-managed/Astra_Lavender_Icon.png')
  cp('apps/astra/astra-lavender','.local/bin/astra-lavender',True)
  for n in ('astra.desktop','astra-lavender.desktop'):cp('apps/astra/'+n,'.local/share/applications/'+n,True)
 else:say('Astra not installed; repository includes theme for later installation.')
 if shutil.which('gnome-software'):
  base=HOME/'.local/share/smoky-lavender-software'
  for n in ('prepare.py','store.css'):put(ROOT/'apps/gnome-software'/n,base/n)
  if run(sys.executable,base/'prepare.py').returncode==0:cp('apps/gnome-software/90-smoky-lavender-store.conf','.config/systemd/user/gnome-software.service.d/90-smoky-lavender-store.conf',True)
  else:say('GNOME Software overlay unsupported; current store retained.')
 if shutil.which('photocraft'):photo()
 cp('apps/chrome/apply.py','.local/bin/lavender-chrome-theme',True)
 run(sys.executable,HOME/'.local/bin/lavender-chrome-theme')
def sync(compatible):
 names=['lavender-clock-theme','lavender-native-apps-sync','lavender-spotify-theme']
 if compatible:names+=['lavender-shell-dock-sync','lavender-quick-settings-sync','lavender-dhruva','lavender-gnome-sync']
 for n in names:cp('scripts/'+n,'.local/bin/'+n,True)
 for n in ('lavender-clock-theme.service','lavender-clock-theme.timer','lavender-native-apps-sync.service'):cp('config/systemd/'+n,'.config/systemd/user/'+n)
 for p in sorted((ROOT/'config/systemd/lavender-clock-theme.service.d').glob('*.conf')):
  if not compatible and ('shell-dock' in p.name or 'quick-settings' in p.name):continue
  put(p,HOME/'.config/systemd/user/lavender-clock-theme.service.d'/p.name)
 run('systemctl','--user','daemon-reload',check=True)
 run('systemctl','--user','enable','--now','lavender-native-apps-sync.service',check=True)
 run('systemctl','--user','restart','lavender-native-apps-sync.service',check=True)
 run('systemctl','--user','enable','--now','lavender-clock-theme.timer',check=True)
 if run('systemctl','--user','start','lavender-clock-theme.service').returncode:say('One clock hook failed; inspect its user journal.')
 say('Day/night schedule active: 06:00 and 18:00.')
def check():
 for p in ROOT.rglob('*'):
  if '.git' in p.relative_to(ROOT).parts:continue
  if p.is_symlink() and (not p.exists() or not p.resolve().is_relative_to(ROOT)):raise RuntimeError('Invalid link: '+str(p))
  if p.is_file() and p.suffix=='.py':compile(p.read_bytes(),str(p),'exec')
  if p.is_file() and p.suffix=='.json':json.loads(p.read_text())
 for p in (ROOT/'assets/icons').glob('*.tar.gz'):
  with tarfile.open(p) as ar:
   for m in ar:
    if Path(m.name).is_absolute() or '..' in Path(m.name).parts:raise RuntimeError('Unsafe archive entry')
 for n in ('Lisa-Day.png','Lisa-Night.png','logo-fixed.png'):assert (ROOT/'assets/wallpapers'/n).read_bytes()[:8]==b'\x89PNG\r\n\x1a\n'
 for p in [ROOT/'install.sh',*ROOT.glob('scripts/*.sh'),*ROOT.glob('scripts/lavender-*'),ROOT/'apps/astra/astra-lavender',ROOT/'apps/lightcraft/lightcraft-lavender']:
  if not p.is_file():continue
  if 'python' in p.read_text().splitlines()[0]:compile(p.read_bytes(),str(p),'exec')
  else:run('bash','-n',p,check=True)
 say('Portable payload and syntax checks passed. No system changes made.')
def configure_prompt():
 cp('config/zsh/p10k.zsh','.p10k.zsh')
 rc=HOME/'.zshrc'
 if rc.is_symlink():say('Existing .zshrc symlink retained.');return
 existing=rc.read_text() if rc.is_file() else ''
 if '.p10k.zsh' in existing:return
 marker='# BEGIN SMOKY LAVENDER PROMPT'
 if marker in existing:return
 block='\n'+marker+'\n'
 if 'powerlevel10k.zsh-theme' not in existing and 'cachyos-config.zsh' not in existing:
  block+='if [[ -r /usr/share/zsh-theme-powerlevel10k/powerlevel10k.zsh-theme ]]; then\n  source /usr/share/zsh-theme-powerlevel10k/powerlevel10k.zsh-theme\nfi\n'
 block+='[[ ! -f ~/.p10k.zsh ]] || source ~/.p10k.zsh\n# END SMOKY LAVENDER PROMPT\n'
 write('.zshrc',existing.rstrip()+'\n'+block,0o600)
def main():
 global BACKUP
 p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');opt=p.parse_args()
 if opt.check:return check()
 if os.geteuid()==0:raise SystemExit('Run as normal user.')
 BACKUP=HOME/'.local/state/lavender-restore'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f');BACKUP.mkdir(parents=True,mode=0o700)
 say('Local backup: '+str(BACKUP));compatible=shell_ok()
 core(compatible);apps();sync(compatible)
 configure_prompt()
 say('Finished. Log out/in for Shell extensions; reopen applications.')
if __name__=='__main__':main()
