#!/usr/bin/env python3
import hashlib, json, zipfile, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]; out=Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
source=[p for d in ('src','tools','tests','bank','reference') for p in (root/d).rglob('*') if p.is_file() and '__pycache__' not in p.parts]+[root/'README.md',root/'build.sh']
pkg=root/'deploy'; dist=[p for p in pkg.rglob('*') if p.is_file() and p.name!='MANIFEST_SHA256.json']
for name,files,base in [('GUNNSHOT_ALPHA06_SOURCE.zip',source,root),('GUNNSHOT_ALPHA06_MPC.zip',dist,pkg)]:
 manifest={str(p.relative_to(base)):sha(p) for p in sorted(files)}
 with zipfile.ZipFile(out/name,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
  for p in sorted(files):z.write(p,str(p.relative_to(base)))
  # Put manifest inside root of deploy folder to maintain a one-root installable.
  key='MANIFEST_SHA256.json' if base==root else 'OMEPRASOUL - VST - GUNNSHOT/MANIFEST_SHA256.json'
  z.writestr(key,json.dumps(manifest,indent=2))
 with zipfile.ZipFile(out/name) as z:
  assert z.testzip() is None
  for path,digest in manifest.items():assert hashlib.sha256(z.read(path)).hexdigest()==digest
 print(name,(out/name).stat().st_size, 'bytes;',len(files),'verified files;',sha(out/name))
