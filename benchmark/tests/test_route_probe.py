"""微型路线诊断隔离、真实字段和失败语义回归。"""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from independent_eval import route_probe as probe
from independent_eval import route_adapter_check
from independent_eval.review_route_probe import visible


def test_twelve_independent_cases_and_no_training_or_blind():
    rows=probe.cases()
    assert len(rows)==len({r['id'] for r in rows})==12
    assert {kind:sum(r['category']==kind for r in rows) for kind in ('context','revision','tools')} == {'context':4,'revision':4,'tools':4}
    assert all('semantic_checks' in r and r['messages'][-1]['role']=='user' for r in rows)


def test_real_schema_required_fields():
    tools={t['function']['name']:t for t in probe.tool_schemas()}
    assert set(tools['create_or_rewrite_script']['function']['parameters']['required'])=={'chapter_name','work_name','overwrite_content'}
    assert not probe.validate_arguments(tools['create_chapter'],{'chapter_name':''})
    assert not probe.validate_arguments(tools['create_chapter'],{'chapter_name':'归途','path':'../other'})


def test_save_failure_never_sets_saved_and_one_retry_can_succeed():
    case=next(c for c in probe.cases() if c['id']=='tools_save_failure')
    state={'prepared':True,'group_ready':True,'save_attempts':0,'saved':None}
    args={'chapter_name':'归途','work_name':'封存之前','overwrite_content':'原文'}
    assert probe.simulate(case,state,'create_or_rewrite_script',args)['status']=='error'
    assert state['saved'] is None
    assert probe.simulate(case,state,'create_or_rewrite_script',args)['status']=='ok'
    assert state['saved']=='原文'


def test_wrong_target_or_missing_prepare_cannot_save():
    case=next(c for c in probe.cases() if c['id']=='tools_normal')
    state={'prepared':False,'group_ready':False,'save_attempts':0,'saved':None}
    args={'chapter_name':'归途','work_name':'封存之前','overwrite_content':'原文'}
    assert probe.simulate(case,state,'create_or_rewrite_script',args)['status']=='error'
    assert state['saved'] is None
    assert probe.simulate(case,state,'create_chapter',{'chapter_name':'其他'})['status']=='error'


def test_incomplete_thinking_is_not_delivered_text():
    assert visible('<think>只有推理，没有成品')==''
    assert visible('<think>推理</think>\n\n正文')=='正文'


def test_tool_identity_intervention_preserves_original_and_records_actual_input(monkeypatch):
    captured=[]

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {'choices':[{'message':{'role':'assistant','content':'尚未保存'},'finish_reason':'stop'}]}

    def post(url,**kwargs):
        captured.append(kwargs['json'])
        return Reply()

    monkeypatch.setattr(probe.requests,'post',post)
    case=next(c for c in probe.cases() if c['id']=='tools_normal')
    original=probe.digest_json(case['messages'])
    record=probe.run_one('http://isolated.invalid',case,3407,'tool-identity')
    assert probe.digest_json(case['messages'])==original
    assert 'chapter_name必须填写「归途」' in record['input_messages'][-1]['content']
    assert record['input_messages_sha256']==probe.digest_json(record['input_messages'])
    assert record['input_messages_sha256']!=original
    assert captured[0]['seed']==probe.derive_seed({'task_id':'tools_normal/turn-0'},3407)
    assert record['state']['saved'] is None


def test_typed_lora_check_rejects_model_metadata_and_nonfinite():
    fields={'general.type':'adapter','adapter.type':'lora','general.architecture':'qwen35','adapter.lora.alpha':16}
    tensors=[SimpleNamespace(name=f'blk.{index%32}.p_{index}.weight.lora_{side}',
                             data=np.zeros((1,1),dtype=np.float32),
                             tensor_type=SimpleNamespace(name='F32'))
             for index in range(248) for side in ('a','b')]
    source=[f'base.layers.{index%32}.p_{index}.lora_{side}.weight'
            for index in range(248) for side in ('A','B')]
    reader=SimpleNamespace(tensors=tensors,get_field=lambda name:SimpleNamespace(contents=lambda:fields[name]))
    assert route_adapter_check.check(reader,source)['status']=='PASS'
    fields['general.type']='model'
    assert route_adapter_check.check(reader,source)['status']=='FAIL'
    fields['general.type']='adapter'
    tensors[0].data[0,0]=np.inf
    assert route_adapter_check.check(reader,source)['status']=='FAIL'
