"""Developer-only validation of hash-verified authored fixtures; never an Agent tool."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy


def validate(base=None):
    base=Path(base or Path(__file__).parent)
    manifest=json.loads((base/'manifest.json').read_text())
    ids=set()
    for case in manifest['cases']:
        assert case['id'] not in ids
        ids.add(case['id'])
        root=base/'fixtures'/case['id']/'repo'
        assert set(p.name for p in root.iterdir() if p.is_file())==set(case['hashes'])
        for name,digest in case['hashes'].items():
            assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest
        assert all(1<=line<=len((root/'module.py').read_text().splitlines()) for line in case['expected_lines'])
        module=runpy.run_path(str(root/'module.py'))
        failures=0
        for probe in case['probes']:
            args=deepcopy(probe['args'])
            error=None
            try:
                actual=module[probe['fn']](*args)
                if probe.get('kind')=='independent_rows':
                    actual=actual[0] is not actual[1]
                actual=deepcopy(actual)
            except Exception as exc:
                error=type(exc).__name__; actual=None
            passed=error==probe['exception'] if 'exception' in probe else error is None and actual==probe['expected']
            if 'input_after' in probe:
                passed=passed and args==probe['input_after']
            failures+=not passed
        assert bool(failures)==case['defect'],f'Oracle disagrees: {case["id"]}'
    assert len(ids)==24 and sum(c['defect'] for c in manifest['cases'])==18
    return {'status':'PASS-WITH-LIMITATIONS','cases':24,'defective':18,'clean':6,
            'limitations':['synthetic development data','correlated bug families','one sample per arm','not held-out independent data']}

if __name__=='__main__':
    print(json.dumps(validate(),indent=2))
