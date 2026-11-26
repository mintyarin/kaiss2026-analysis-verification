"""Byte-verify all stable result JSON, CSV and deterministic gzip artifacts."""
import argparse
import hashlib
import json
from pathlib import Path


def manifest(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and
            (p.suffix in {'.json','.csv'} or p.name.endswith('.csv.gz'))}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--reference',type=Path)
    p.add_argument('--write-manifest',type=Path)
    p.add_argument('--output',type=Path,default=Path('logs/core_hash_check.json'))
    a=p.parse_args()
    files=manifest(a.results.resolve())
    if a.write_manifest:
        a.write_manifest.parent.mkdir(exist_ok=True,parents=True)
        a.write_manifest.write_text(json.dumps({'algorithm':'SHA-256','scope':'All result JSON/CSV/CSV.gz; excludes logs and rendered media timestamps','files':files},indent=2)+'\n',encoding='utf-8')
    out={'checked_files':len(files),'status':'manifest_generated'}
    if a.reference:
        old=json.loads(a.reference.read_text(encoding='utf-8'))['files']
        out.update(missing=sorted(old.keys()-files.keys()),added=sorted(files.keys()-old.keys()),changed=sorted(k for k in old.keys()&files.keys() if old[k]!=files[k]))
        out['status']='passed' if not(out['missing'] or out['added'] or out['changed']) else 'failed'
    a.output.parent.mkdir(exist_ok=True,parents=True)
    a.output.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(out,indent=2))
    if out['status']=='failed':raise SystemExit(1)


if __name__=='__main__':main()
