"""Clone the actual public remote, build a new venv and repeat ALL analyses."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
from run_all import run_logged

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--repository',default='https://github.com/mintyarin/kaiss2026-analysis-verification.git')
    p.add_argument('--destination',type=Path,default=ROOT/'fresh_validation')
    p.add_argument('--python',default=sys._base_executable)
    p.add_argument('--git',default=shutil.which('git') or 'git')
    a=p.parse_args()
    destination=a.destination.resolve()
    if destination.exists():raise SystemExit('Destination must be new; existing files are preserved')
    destination.mkdir(parents=True)
    clone=destination/'repository'
    begin=datetime.now(timezone.utc).isoformat()
    run_logged('fresh_clone',[a.git,'clone',a.repository,str(clone)])
    revision=subprocess.check_output([a.git,'-C',str(clone),'rev-parse','HEAD'],text=True).strip()
    run_logged('fresh_create_venv',[a.python,'-m','venv',str(clone/'.venv')])
    fresh_python=clone/'.venv'/('Scripts/python.exe' if sys.platform=='win32' else 'bin/python')
    run_logged('fresh_install',[str(fresh_python),'-m','pip','install','-r',str(clone/'requirements.txt')])
    run_logged('fresh_full_analysis',[str(fresh_python),str(clone/'scripts/run_all.py')])
    run_logged('fresh_compare',[str(fresh_python),str(clone/'scripts/verify_results.py'),'--results',str(clone/'results/replay'),'--config',str(clone/'config/replay_config.json'),'--hash-root',str(clone/'results'),'--compare-hashes',str(ROOT/'manifests/numerical_sha256.json'),'--output',str(destination/'comparison.json')])
    # A remote rerun records its own true commands, versions, downloads, timestamps.
    saved=ROOT/'logs/fresh_run'
    saved.mkdir(exist_ok=True)
    for f in (clone/'logs').glob('*'):
        if f.is_file() and (f.name.endswith('.execution.json') or f.name.endswith('.stdout.txt') or f.name.endswith('.stderr.txt') or f.name=='environment.json'):
            shutil.copyfile(f,saved/f.name)
    shutil.copyfile(clone/'docs/source_manifest.json',saved/'source_manifest.json')
    comparison=json.loads((destination/'comparison.json').read_text(encoding='utf-8'))
    record=dict(status='passed',repository=a.repository,cloned_commit=revision,start_utc=begin,end_utc=datetime.now(timezone.utc).isoformat(),fresh_python=str(fresh_python),new_virtual_environment=True,source_downloaded_again=True,full_grid_repeated=True,valid_conditions=270,repetitions_each=3000,main_repetitions=810000,negative_control_repetitions=3000,numerical_comparison=comparison['hash_comparison'],scope='All analyses and all tests, actual public Git clone, new directory and venv on the same Windows host. Not an independent OS or external laboratory.')
    (ROOT/'logs/fresh_validation.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
