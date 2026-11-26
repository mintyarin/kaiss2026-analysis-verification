"""Package only tracked public files and record SHA-256; never include raw/private data."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--git',default=shutil.which('git') or 'git')
    p.add_argument('--output',type=Path,default=ROOT/'dist/2026-11-27_KAISS2026_Verification_v01.zip')
    a=p.parse_args()
    tracked=subprocess.check_output([a.git,'-C',str(ROOT),'ls-files','-z']).decode().split('\0')
    files=[f for f in tracked if f and f!='manifests/FILES.sha256' and not f.startswith(('private/','data/','.venv/','fresh_validation/','dist/','.git/'))]
    if len(files)!=len([f for f in tracked if f and f!='manifests/FILES.sha256']):raise ValueError('Private or raw files were accidentally tracked')
    hashes={f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in sorted(files)}
    manifest=ROOT/'manifests/FILES.sha256'
    manifest.parent.mkdir(exist_ok=True)
    manifest.write_text(''.join(f'{h}  {f}\n' for f,h in hashes.items()),encoding='utf-8',newline='\n')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.output,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in sorted(files)+['manifests/FILES.sha256']:
            z.write(ROOT/f,'kaiss2026-verification/'+f)
    with zipfile.ZipFile(a.output) as z:
        if z.testzip() is not None:raise ValueError('ZIP CRC failure')
        for f,h in hashes.items():
            if hashlib.sha256(z.read('kaiss2026-verification/'+f)).hexdigest()!=h:raise ValueError('ZIP hash mismatch '+f)
    digest=hashlib.sha256(a.output.read_bytes()).hexdigest()
    a.output.with_suffix('.zip.sha256').write_text(digest+'  '+a.output.name+'\n',encoding='utf-8')
    print(json.dumps({'zip':str(a.output),'files':len(files)+1,'bytes':a.output.stat().st_size,'sha256':digest,'zip_crc_and_all_file_hashes':'passed'},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
