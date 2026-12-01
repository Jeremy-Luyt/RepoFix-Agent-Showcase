"""Explicit, budgeted paid evaluation. No retries and no credentials on disk."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
from threading import Lock
import time

import requests

from src.agent import Agent, SYSTEM_PROMPT
from src.chat_client import ChatClient, ModelError
from src.config import Settings
from src.repository_tools import RepositoryTools
from src.security import sanitize
from benchmarks.score import parse_prediction
from benchmarks.validate import validate

TASK='''依据 README 中明确的输入范围和行为约定，找出 module.py 中可复现的实际缺陷。
不要报告风格、类型扩展、猜测性问题；无缺陷则 findings 为空。不得执行代码、测试或修改文件。
最终仅返回 JSON 对象（不要 Markdown 标题），格式：
{"findings":[{"path":"module.py","line":整数,"description":"中文简述触发输入、错误行为、原因和修复；最多200字"}],"limitations":[]}
行号必须引用导致缺陷的准确代码行；只有缺陷本身位于默认参数等定义处时才引用定义行。'''


class Budget:
    def __init__(self, max_requests=192, max_tokens=400000):
        self.max_requests=max_requests;self.max_tokens=max_tokens
        self.requests=0;self.tokens=0;self.reserved=0;self.stopped=False
        self.lock=Lock()

    def reserve(self, payload):
        estimate=len(json.dumps(payload,ensure_ascii=False).encode())+4096
        with self.lock:
            if self.stopped or self.requests>=self.max_requests or self.tokens+self.reserved+estimate>self.max_tokens:
                self.stopped=True
                raise ModelError('Global evaluation budget exhausted')
            self.requests+=1;self.reserved+=estimate
        return estimate

    def finish(self, reserve, usage=None, stop=False):
        with self.lock:
            # Without service usage, charge the entire conservative reservation.
            self.tokens+=usage['total_tokens'] if usage and 'total_tokens' in usage else reserve
            self.reserved-=reserve
            self.stopped=self.stopped or stop


class MeteredSession(requests.Session):
    def __init__(self,budget,records):
        super().__init__();self.trust_env=False
        self.budget=budget;self.records=records

    def post(self,*args,**kwargs):
        reserve=self.budget.reserve(kwargs['json'])
        record={'request_number':len(self.records)+1}
        self.records.append(record)
        started=time.perf_counter()
        try:
            response=super().post(*args,**kwargs)
        except Exception:
            record.update(transport_error=True,elapsed_seconds=round(time.perf_counter()-started,4))
            self.budget.finish(reserve,stop=True)
            raise
        record['http_status']=response.status_code
        if not 200<=response.status_code<300:
            record['elapsed_seconds']=round(time.perf_counter()-started,4)
            self.budget.finish(reserve,stop=True)
            return response
        original=response.iter_content
        def chunks(*a,**kw):
            data=bytearray();usage=None
            try:
                for chunk in original(*a,**kw):
                    if len(data)+len(chunk)<=256*1024:
                        data.extend(chunk)
                    yield chunk
                payload=json.loads(data)
                usage=payload.get('usage')
                if not isinstance(usage,dict) or type(usage.get('total_tokens')) is not int:
                    usage=None
                    raise ModelError('Service token usage missing')
                record['usage']=usage;record['model']=payload.get('model')
            finally:
                record['elapsed_seconds']=round(time.perf_counter()-started,4)
                self.budget.finish(reserve,usage,stop=usage is None)
        response.iter_content=chunks
        return response


def evaluate(case,arm,settings,budget):
    base=Path(__file__).parent
    root=base/'fixtures'/case['id']/'repo'
    records=[]
    client=ChatClient(settings,MeteredSession(budget,records))
    started=time.perf_counter()
    try:
        if arm=='agent':
            result=Agent(root,client,settings).run(TASK)
        else:
            tools=RepositoryTools(root,secrets=client.secrets)
            code='\n\n'.join(f'FILE {name}\n'+tools.dispatch('read_file',{'path':name})['content'] for name in sorted(case['hashes']))
            messages=[{'role':'system','content':SYSTEM_PROMPT+'\n本次是直接代码对照，不提供工具。全部允许读取的文件已附在用户消息中，直接分析。'},
                      {'role':'user','content':TASK+'\n\n'+code}]
            message=client.complete(messages,[])
            if message.get('tool_calls'):
                raise ModelError('Direct arm attempted tools')
            result={'ok':True,'status':'completed','summary':message['content'],'tool_calls':0,'events':[]}
    except Exception:
        result={'ok':False,'status':'model_error','summary':'模型请求失败或预算停止，未自动重试。','tool_calls':0,'events':[]}
    finally:
        client.close()
    row={'case_id':case['id'],'arm':arm,'elapsed_seconds':round(time.perf_counter()-started,4),
         'status':result['status'],'tool_calls':result['tool_calls'],'requests':records,'report':result,'parse_ok':False}
    if result['status']=='completed':
        try:
            row['prediction']=parse_prediction(result['summary']);row['parse_ok']=True
        except (ValueError,TypeError,KeyError,IndexError):
            row['parse_error']='invalid_findings_json'
    return sanitize(row,client.secrets)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--online',action='store_true',required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--cases',nargs='*')
    parser.add_argument('--workers',type=int,choices=[1,2],default=2)
    args=parser.parse_args()
    base=Path(__file__).parent
    integrity=validate()
    settings=Settings.from_env(timeout=60,max_rounds=6,max_tool_calls=12)
    if not settings.api_key:
        parser.error('DEEPSEEK_API_KEY required; never pass the key as a CLI argument')
    manifest_bytes=(base/'manifest.json').read_bytes()
    manifest=json.loads(manifest_bytes)
    selected=[c for c in manifest['cases'] if not args.cases or c['id'] in args.cases]
    if args.cases and set(args.cases)!={c['id'] for c in selected}:
        parser.error('Unknown case ID')
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'rows').mkdir(exist_ok=True)
    config={'dataset_sha256':hashlib.sha256(manifest_bytes).hexdigest(),
            'protocol_sha256':hashlib.sha256((base/'protocol.md').read_bytes()).hexdigest(),
            'model':settings.model,'max_rounds':6,'max_tool_calls':12,'max_requests':192,'max_tokens':400000,
            'workers':args.workers,'integrity':integrity,'task':TASK,'pricing_source':'https://api-docs.deepseek.com/quick_start/pricing/'}
    existing=args.output/'config.json'
    if existing.exists():
        assert json.loads(existing.read_text())==config,'Cannot resume a different frozen configuration'
    else:
        existing.write_text(json.dumps(config,ensure_ascii=False,indent=2))
    budget=Budget()
    for p in (args.output/'rows').glob('*.json'):
        row=json.loads(p.read_text())
        budget.requests+=len(row['requests'])
        budget.tokens+=sum(r.get('usage',{}).get('total_tokens',0) for r in row['requests'])
        if any('usage' not in r or r.get('http_status')!=200 for r in row['requests']):
            budget.stopped=True
    def pair(case):
        arms=['agent','direct'] if int(case['id'][-2:])%2 else ['direct','agent']
        for arm in arms:
            path=args.output/'rows'/f'{case["id"]}_{arm}.json'
            if path.exists():
                continue
            if budget.stopped:
                return
            row=evaluate(case,arm,settings,budget)
            encoded=json.dumps(row,ensure_ascii=False,indent=2)
            assert settings.api_key not in encoded
            path.write_text(encoded)
            print(json.dumps({'case':case['id'],'arm':arm,'status':row['status'],'parsed':row['parse_ok'],'tools':row['tool_calls'],'seconds':row['elapsed_seconds']}),flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(pair,c) for c in selected]):
            future.result()
    print(json.dumps({'recorded_rows':len(list((args.output/'rows').glob('*.json'))),'requests':budget.requests,'tokens':budget.tokens,'stopped':budget.stopped}),flush=True)

if __name__=='__main__':
    main()
