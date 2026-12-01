"""Read-only pre-publication checks. Never prints matching credential content."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

RULES={
    'provider_key': re.compile(rb'\b(?:sk-[A-Za-z0-9]{24,}|gh[pousr]_[A-Za-z0-9_]{30,}|github_pat_[A-Za-z0-9_]{30,})\b'),
    'private_key_block': re.compile(rb'(?m)^-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----\s*$'),
    'aws_access_key': re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
}


def audit(root,extra=None):
    root=Path(root)
    run=lambda *args: subprocess.check_output(['git',*args],cwd=root)
    tracked=run('ls-files','-z').split(b'\0')
    paths=[p.decode() for p in tracked if p]
    forbidden=[p for p in paths if (Path(p).name=='.env' or Path(p).name.startswith('.env.') and Path(p).name!='.env.example') or '.venv' in Path(p).parts]
    hits=[]
    checked=set()
    # Scan every unique historical blob reachable from all local refs, not just HEAD.
    for entry in run('rev-list','--objects','--all').splitlines():
        oid=entry.split(b' ',1)[0].decode()
        if oid in checked or run('cat-file','-t',oid).strip()!=b'blob':
            continue
        checked.add(oid)
        data=run('cat-file','blob',oid)
        for name,pattern in RULES.items():
            if pattern.search(data):
                hits.append({'object_sha':oid,'rule':name})
    scanned_current=0
    for directory in [root,*( [Path(extra)] if extra else [])]:
        candidates=[directory/p for p in paths] if directory==root else directory.rglob('*')
        for p in candidates:
            if not p.is_file() or any(part in {'.git','__pycache__','build','dist'} for part in p.relative_to(directory).parts):
                continue
            scanned_current+=1
            for name,pattern in RULES.items():
                if pattern.search(p.read_bytes()):
                    hits.append({'path':str(p.relative_to(directory)),'rule':name})
    return {'date_utc':datetime.now(timezone.utc).isoformat(),
            'head':run('rev-parse','HEAD').decode().strip(),'reachable_historical_blobs_scanned':len(checked),
            'current_files_scanned':scanned_current,'credential_pattern_hits':hits,'forbidden_tracked_paths':forbidden,
            'status':'PASS' if not hits and not forbidden else 'FAIL',
            'limitations':['Pattern scan is not proof of absence of arbitrary encoded secrets.','Only synthetic fixture/report data and user-owned source are intended for public publication.']}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',required=True,type=Path)
    parser.add_argument('--extra',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    report=audit(args.repo,args.extra)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    raise SystemExit(0 if report['status']=='PASS' else 1)
