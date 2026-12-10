"""Strip evaluator-only answer keys from user supplied pack for runtime import.
Does not mutate the original ZIP. Safe offline build artifact preparation.
"""
import argparse, zipfile, hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('target');args=p.parse_args()
Path(args.target).parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(args.source) as zin, zipfile.ZipFile(args.target,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as zout:
    expanded=0
    for info in zin.infolist():
        name=info.filename
        if not name.startswith('CH031_DV360_Synthetic_Datasets/') or name.startswith('/') or '\\' in name or '..' in Path(name).parts: raise ValueError('Untrusted ZIP member path')
        if (info.external_attr >> 16) & 0o170000 == 0o120000: raise ValueError('Symlink not allowed')
        if '_answer_key/' in name:continue
        if info.is_dir():continue
        expanded+=info.file_size
        if expanded>100_000_000:raise ValueError('ZIP expansion limit exceeded')
        zout.writestr(name,zin.read(info))
print('Runtime dataset ZIP:',args.target,'bytes:',Path(args.target).stat().st_size,'sha256:',hashlib.sha256(Path(args.target).read_bytes()).hexdigest())
