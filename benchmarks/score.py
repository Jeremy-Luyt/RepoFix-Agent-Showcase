"""Strict output parsing and ground-truth metrics; never uses an LLM judge."""
import argparse
import json
from pathlib import Path
from statistics import mean


def parse_prediction(text):
    text=text.strip()
    if text.startswith('```') and text.endswith('```'):
        text=text.split('\n',1)[1].rsplit('```',1)[0].strip()
    value=json.loads(text)
    if not isinstance(value,dict) or not isinstance(value.get('findings'),list):
        raise ValueError('Expected findings array')
    if len(value['findings'])>20:
        raise ValueError('Too many findings')
    for finding in value['findings']:
        if (not isinstance(finding,dict) or not isinstance(finding.get('path'),str)
            or type(finding.get('line')) is not int or finding['line']<1
            or not isinstance(finding.get('description'),str) or not finding['description'].strip()):
            raise ValueError('Malformed finding')
    return value


def score_row(case,row,review):
    predictions=row.get('prediction',{}).get('findings',[])
    if len(review)!=len(predictions):
        raise ValueError('Manual review must cover each finding')
    candidates=[i for i,r in enumerate(review) if case['defect'] and r['issue_correct']]
    exact=lambda i: predictions[i]['path']==case['expected_path'] and predictions[i]['line'] in case['expected_lines']
    chosen=next((i for i in candidates if exact(i)),candidates[0] if candidates else None)
    found=chosen is not None
    return {'completed':row.get('status')=='completed','parsed':row.get('parse_ok',False),
            'detected':int(found),'localized':int(found and exact(chosen)),
            'correct_explanation':int(found and review[chosen]['explanation_correct']),
            'findings':len(predictions),'false_findings':len(predictions)-int(found),
            'clean_false_alarm':int(not case['defect'] and bool(predictions))}


def aggregate(manifest,rows,reviews):
    by_id={c['id']:c for c in manifest['cases']}
    results={}
    for arm in ('agent','direct'):
        selected=[r for r in rows if r['arm']==arm]
        if len({r['case_id'] for r in selected})!=len(selected):
            raise ValueError('Duplicate case/arm result')
        scores=[score_row(by_id[r['case_id']],r,reviews[r['case_id']+'/'+arm]) for r in selected]
        totals={key:sum(s[key] for s in scores) for key in scores[0]} if scores else {}
        total_usage={key:sum(req.get('usage',{}).get(key,0) for r in selected for req in r['requests'])
                     for key in ('prompt_tokens','completion_tokens','total_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens')}
        hit=total_usage['prompt_cache_hit_tokens'];miss=total_usage['prompt_cache_miss_tokens'];out=total_usage['completion_tokens']
        defects=sum(c['defect'] for c in manifest['cases']);clean=len(by_id)-defects
        rate=lambda n,d: n/d if d else None
        results[arm]={'cases_expected':len(by_id),'cases_attempted':len(selected),**totals,
            'localization_success_rate':rate(totals.get('localized',0),defects),
            'issue_detection_recall':rate(totals.get('detected',0),defects),
            'evidence_line_accuracy':rate(totals.get('localized',0),totals.get('detected',0)),
            'clean_false_positive_rate':rate(totals.get('clean_false_alarm',0),clean),
            'false_discovery_rate':rate(totals.get('false_findings',0),totals.get('findings',0)),
            'mean_elapsed_seconds':mean(r['elapsed_seconds'] for r in selected) if selected else None,
            'mean_tool_calls':mean(r['tool_calls'] for r in selected) if selected else None,
            'mean_model_requests':mean(len(r['requests']) for r in selected) if selected else None,
            'usage':total_usage,'estimated_cost_usd':{'off_peak':(hit*.003+miss*.15+out*.6)/1e6,
                                                  'peak':(hit*.006+miss*.3+out*1.2)/1e6},
            'mean_estimated_cost_usd':{'off_peak':(hit*.003+miss*.15+out*.6)/1e6/len(selected) if selected else None,
                                       'peak':(hit*.006+miss*.3+out*1.2)/1e6/len(selected) if selected else None}}
    return results


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',required=True,type=Path)
    args=parser.parse_args()
    base=Path(__file__).parent
    rows=[json.loads(p.read_text()) for p in sorted((args.run/'rows').glob('*.json'))]
    result=aggregate(json.loads((base/'manifest.json').read_text()),rows,json.loads((args.run/'review.json').read_text()))
    (args.run/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
