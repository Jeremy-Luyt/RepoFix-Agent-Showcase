from copy import deepcopy
import json

import pytest

from benchmarks.build_dataset import build
from benchmarks.run import Budget
from benchmarks.score import aggregate,parse_prediction,score_row
from benchmarks.validate import validate
from src.chat_client import ModelError


def test_dataset_and_oracle_integrity(tmp_path):
    build(tmp_path)
    assert validate(tmp_path)['cases']==24
    root=tmp_path/'fixtures/case_01/repo/module.py'
    root.write_text(root.read_text()+'\n')
    with pytest.raises(AssertionError):
        validate(tmp_path)


def test_exact_line_and_semantic_issue_are_separate():
    case={'defect':True,'expected_path':'module.py','expected_lines':[5]}
    row={'status':'completed','parse_ok':True,'prediction':{'findings':[{'path':'module.py','line':4,'description':'correct issue'}]}}
    review=[{'issue_correct':True,'explanation_correct':False}]
    score=score_row(case,row,review)
    assert score['detected']==1 and score['localized']==0 and score['correct_explanation']==0
    row['prediction']['findings'].append({'path':'module.py','line':5,'description':'same issue'})
    score=score_row(case,row,review+[{'issue_correct':True,'explanation_correct':True}])
    assert score['localized']==1 and score['false_findings']==1


def test_clean_false_alarm_and_malformed_outputs():
    case={'defect':False,'expected_path':None,'expected_lines':[]}
    row={'prediction':{'findings':[{'path':'module.py','line':2,'description':'style'}]}}
    score=score_row(case,row,[{'issue_correct':False,'explanation_correct':True}])
    assert score['clean_false_alarm']==1 and score['false_findings']==1
    for text in ('not json','{}','{"findings":[{"path":"x","line":true,"description":"bad"}]}'):
        with pytest.raises((ValueError,TypeError)):
            parse_prediction(text)
    assert parse_prediction('```json\n{"findings":[]}\n```')['findings']==[]


def test_budget_reservation_and_accounting():
    budget=Budget(max_requests=1,max_tokens=10000)
    reserve=budget.reserve({})
    budget.finish(reserve,{'total_tokens':10})
    assert budget.tokens==10 and budget.reserved==0
    with pytest.raises(ModelError):
        budget.reserve({})


def test_failure_remains_in_denominator():
    manifest={'cases':[{'id':'a','defect':True,'expected_path':'module.py','expected_lines':[1]},
                       {'id':'b','defect':False,'expected_path':None,'expected_lines':[]}]}
    rows=[{'case_id':'a','arm':'agent','status':'model_error','parse_ok':False,'elapsed_seconds':2,'tool_calls':1,'requests':[]}]
    result=aggregate(manifest,rows,{'a/agent':[]})
    assert result['agent']['localization_success_rate']==0
    assert result['agent']['cases_expected']==2 and result['agent']['cases_attempted']==1
