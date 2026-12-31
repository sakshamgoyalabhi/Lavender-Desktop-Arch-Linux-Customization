#!/usr/bin/env python3
from pathlib import Path
import hashlib
root=Path(__file__).resolve().parent.parent
manifest=root/'metadata/SHA256SUMS'
names={line.split('  ',1)[1] for line in manifest.read_text().splitlines()}
names.update(str(p.relative_to(root)) for p in (root/'metadata').glob('current-*') if p.is_file())
names.update(str(p.relative_to(root)) for p in (root/'metadata').glob('restore-*') if p.is_file())
names.update(['README.md','docs/graphics/restore-overview.svg','scripts/refresh-checksums.py','scripts/kitty-only.sh','config/gnome/xdg-terminals.list'])
manifest.write_text(''.join(f'{hashlib.sha256((root/n).read_bytes()).hexdigest()}  {n}\n' for n in sorted(names)))
