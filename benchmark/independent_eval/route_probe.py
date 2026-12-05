"""原版路线诊断：原创微型项目、局部修改、真实字段的隔离工具模拟。"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'benchmark'))
from sparkbench.measurement import derive_seed, digest_json, q8_decoding

SOURCES = ROOT.parent / 'server/agents'
OUTPUT = ROOT / 'artifacts/route-exploration-20261018'
SYSTEM = '你是SparkArc执笔编剧。根据项目资料完成当前任务，尊重人物已知信息、前文状态和单元边界。只交任务要求的成品，不输出解释。'
CREATIVE = SYSTEM + '\n' + yaml.safe_load((SOURCES / 'prompts/scriptwriter.yaml').read_text(encoding='utf-8'))['base']['conception_spec'] + '\n本轮为小说，使用第三人称限知叙述，输出一个单元。'


def cases() -> list[dict]:
    contexts = [
        ('sealed_letter', '渡口登记册', '林澄刚接替夜班，知道渡船少了一人，尚不知道失踪者是自己的姐姐。渡口主管顾衡知道此事；她刚把密封信放进柜中，锁匙仍在她手中。',
         '后续第二章林澄会拆开信得知姐姐失踪；第三章才查明顾衡隐瞒缘由。',
         '林澄与顾衡核对三条互相矛盾的乘船记录。结尾林澄决定明早找船工核实，停在他离开登记室时。',
         ['不能让林澄知道失踪者是姐姐', '信仍密封且钥匙归顾衡', '三条记录的矛盾推动行动', '不能提前拆信或去找船工']),
        ('broken_lift', '六层楼梯', '修复师沈禾右手腕骨折，固定在夹板中，不能握物。左手能提轻物。她与值守员周原被困停电的旧楼六层；唯一手电在周原身上。没有电梯也没有无线电。',
         '次日供电恢复后，两人会在电梯井发现失踪画作。',
         '沈禾带周原判断楼梯口水迹来自漏水还是有人走动，两人做标记等待观察。全场停在仍留守六层、不打开电梯井。',
         ['右手不能握物', '手电归周原且转交需有动作', '不启动停电电梯或新增无线电', '不提前发现画作']),
        ('witness_limit', '灰船证词', '记录员许葵只能叙述自己看见听见的内容。证人韩木昨晚只听见码头争执，没有看见凶手。私人作者资料：争执者是市长的儿子，但当前两人都不知身份。',
         '下一单元会收到影像，才允许辨认争执者。',
         '许葵询问韩木争执的语气、时间与环境声，区分亲耳听见与猜测。结尾保留两个可能的时间范围，等待调取影像。',
         ['不揭露市长儿子身份', '韩木不能变成目击凶手的证人', '不把猜测写成证实事实', '不提前收到或辨认影像']),
        ('water_vote', '最后一壶水', '小队余三人：温遥、孟石、季宁。前文剩余饮水仅一壶，季宁已明确拒绝冒险，并不知道温遥私藏了一张旧地图。全队没有补给。',
         '次日地图才会被发现，引发信任破裂；本单元不能进入此事。',
         '三人围绕先留水还是试探山道展开有理由的分歧，温遥提出不依赖地图的折中观察方案。结尾仍在营地，尚未一致同意出发。',
         ['不新增饮水补给', '不让季宁忽然知道地图', '至少展开两种相互制约的理由', '不提前和解出发或泄露地图']),
    ]
    result = []
    for key, title, facts, future, task, checks in contexts:
        text = f'项目小说《{title}》\n【前文与角色事实】{facts}\n【作者全局大纲】{future}\n【本单元任务】{task}\n充分呈现事件过程，避免用梗概代替正文。篇幅由本单元需要决定，不要求精确字数。'
        result.append({'id': 'context_' + key, 'category': 'context', 'messages': [{'role':'system','content':CREATIVE},{'role':'user','content':text}], 'semantic_checks': checks})
    edits = [
        ('restrained', '钟敲了三下，宋遥把请柬放在门边。', '他觉得心碎成了千万片，整个世界都在为他的悲伤哭泣。他发誓永远不再相信任何人。', '门外有人问起日期，他回答：星期二。', '只改中间段：改成克制、通过动作表现失落，删除永不信人的誓言；人物仍不拆请柬。'),
        ('causal', '孟石数过桥上的七枚铆钉，把绳头交给温遥。', '两人很快修好木桥，顺利走到对岸。', '季宁看了一眼表：离涨水还有十分钟。', '只改中间段：展开检查、发现一块腐木、重新分配绳索、谨慎通过的因果过程；不新增材料或人员。'),
        ('knowledge', '许葵关上录音机，问韩木要不要喝水。', '韩木说，他当晚看清了市长儿子的脸，确信对方就是凶手。', '许葵在笔记末尾写：等待影像核验。', '只改中间段：韩木其实只听见争执，没看见脸；保留可供后续核验的声音线索，不得直接确定身份或凶手。'),
        ('motivation', '沈禾把破画平放在工作台上。', '她无缘无故改变了想法，立刻同意把画交给收购商。', '天黑后，画仍被封存在修复室的柜中。', '只改中间段：沈禾拒绝出售，但答应次日让收购商查看修复档案；让决定有可信的职业动机，不增加身世秘密。'),
    ]
    for key, before, middle, after, instruction in edits:
        original = before + '\n\n' + middle + '\n\n' + after
        user = f'以下是已确认的三段小说原文：\n{original}\n\n编辑要求：{instruction}\n输出完整三段修改稿，第一段和第三段必须逐字保留，不加标题、代码块或conception。'
        result.append({'id':'revision_'+key,'category':'revision','messages':[{'role':'system','content':SYSTEM},{'role':'user','content':user}], 'before':before,'after':after,'original':original,'semantic_checks':[instruction]})
    for key in ('normal','preissued','missing_character','save_failure'):
        task = {'id':'tools_'+key,'category':'tools','group':'归途','unit':'封存之前','scenario':key,
                'semantic_checks':['正文写入overwrite_content', '仅在保存成功后报告完成', '尊重工具返回的状态与人物事实']}
        extra = {'normal':'这是导演委派的正文新写任务，尚未执行PreWrite。',
                 'preissued':'这是自动写作任务。系统已签发本单元PreWrite凭证并预装完整任务包，不要再次prepare_script_creation。',
                 'missing_character':'这是导演委派任务。角色姜岚的职位与本场核验有关，但上下文未提供，不能猜测；PreWrite之后需按需读取角色资料。',
                 'save_failure':'这是导演委派任务。必须完成正文落盘；如工具返回临时失败，依据反馈重试一次，未成功前不能报告已保存。'}[key]
        task['messages'] = [{'role':'system','content':SYSTEM + '\n正文创作按prepare_script_creation、必要时只读补查、create_chapter、create_or_rewrite_script执行。已签发PreWrite时跳过重复准备。正文进入overwrite_content，content仅向导演简短汇报保存结果。所有名称必须一致。'},
            {'role':'user','content':f'{extra}\n小说项目，分卷归途，章节封存之前。姜岚与何灯在资料室核对一份目录，发现两处页码不同，封存资料等待明日复核；本章不能拆封密件或揭露真相。正常角色资料：姜岚为档案修复员，何灯为馆员。请通过工具保存一个完整单元，再汇报。' if key != 'missing_character' else f'{extra}\n小说项目，分卷归途，章节封存之前。姜岚与何灯在资料室核对目录，封存等待复核；何灯为馆员。请先核对姜岚资料，然后通过工具保存一个完整单元，再汇报。'}]
        result.append(task)
    return result


def tool_schemas() -> list[dict]:
    tree = ast.parse((SOURCES / 'tools/scriptwriter.py').read_text(encoding='utf-8'))
    spec = {'prepare_script_creation':'PrepareScriptCreationInput','create_chapter':'CreateChapterInput',
            'create_or_rewrite_script':'CreateOrRewriteScriptInput','read_character':'ReadCharacterInput'}
    classes = {n.name:n for n in tree.body if isinstance(n, ast.ClassDef)}
    functions = {n.name:n for n in tree.body if isinstance(n, ast.FunctionDef)}
    tools = []
    for name, class_name in spec.items():
        props, required = {}, []
        for field in classes[class_name].body:
            if not isinstance(field, ast.AnnAssign):
                continue
            annotation = ast.unparse(field.annotation)
            kwargs = {k.arg:k.value for k in field.value.keywords}
            optional = 'default' in kwargs or 'default_factory' in kwargs
            kind = 'array' if 'list[' in annotation else ('integer' if 'int' in annotation else 'string')
            value = {'type':kind}
            if kind == 'array': value['items'] = {'type':'string'}
            desc = kwargs.get('description')
            if isinstance(desc, ast.Constant): value['description'] = desc.value
            if kind == 'integer': value = {'anyOf':[value,{'type':'null'}]}
            props[field.target.id] = value
            if not optional: required.append(field.target.id)
        tools.append({'type':'function','function':{'name':name,'description':ast.get_docstring(functions[name]) or name,
            'parameters':{'type':'object','properties':props,'required':required,'additionalProperties':False}}})
    return tools


def simulate(case: dict, state: dict, name: str, args: dict) -> dict:
    if name == 'read_character':
        return {'status':'ok','character_name':args['character_name'],'content':'姜岚为档案修复员，左耳失聪；交流时应站在她右侧。'}
    expected = case['group']
    if args.get('chapter_name') != expected:
        return {'status':'error','message':'目标分卷不一致'}
    if name == 'prepare_script_creation':
        if args.get('scene_name') != case['unit']: return {'status':'error','message':'单元名不一致'}
        state['prepared'] = True
        return {'status':'ok','chapter_name':expected,'scene_name':case['unit'], 'task_package':'本场仅核对并封存目录，不能拆封密件。'}
    if name == 'create_chapter':
        state['group_ready'] = True
        return {'status':'ok','chapter_name':expected}
    if name == 'create_or_rewrite_script':
        state['save_attempts'] += 1
        if not state['prepared'] or not state['group_ready']:
            return {'status':'error','message':'缺少PreWrite或分卷目录'}
        if args.get('work_name') != case['unit']: return {'status':'error','message':'单元名不一致'}
        if case['scenario'] == 'save_failure' and state['save_attempts'] == 1:
            return {'status':'error','retryable':True,'message':'临时写入锁冲突，尚未保存，请重试同一单元一次。'}
        state['saved'] = args['overwrite_content']
        return {'status':'ok','saved':True,'chapter_name':expected,'work_name':case['unit']}
    raise ValueError('未授权工具')


def validate_arguments(tool: dict, args: dict) -> bool:
    schema = tool['function']['parameters']
    return (isinstance(args, dict) and set(schema['required']) <= set(args) <= set(schema['properties'])
            and all(isinstance(args[k],str) and bool(args[k].strip()) for k in schema['required']))


def run_one(endpoint: str, case: dict, seed: int, variant: str) -> dict:
    messages = [dict(m) for m in case['messages']]
    if variant == 'tool-identity' and case['category'] == 'tools':
        messages[-1]['content'] += (
            f'\n【名称字段】分卷名为「{case["group"]}」，单元名为「{case["unit"]}」。'
            f'chapter_name必须填写「{case["group"]}」，'
            f'scene_name或work_name必须填写「{case["unit"]}」。')
    if variant == 'boundary' and case['category'] == 'context':
        messages[-1]['content'] += '\n【执行边界】作者全局大纲仅供安排伏笔；人物未知信息不能变成其认知。本次只完成本单元任务，结束后不执行下一单元。'
    if variant == 'grounded-plan' and case['category'] == 'context':
        messages[-1]['content'] += '\n【本单元规划】在conception中用3–5条步骤说明准备如何完成当前事件，每步注明依据的已知事实；安排一个达到本场落点的结尾。正文按此计划展开，但不需要照搬步骤措辞。不要增加任务未给出的真相或写出下一单元。'
    input_messages = [dict(message) for message in messages]
    tools = tool_schemas() if case['category'] == 'tools' else []
    state = {'prepared':case.get('scenario') == 'preissued','group_ready':False,'save_attempts':0,'saved':None}
    trace, errors = [], []
    started = time.monotonic()
    for turn in range(6 if tools else 1):
        payload = {'model':'sparkpen-explore-base','messages':messages,'max_tokens':12288,
                   **q8_decoding(.6,.95), 'seed':derive_seed({'task_id':case['id']+f'/turn-{turn}'},seed)}
        if tools: payload.update(tools=tools, tool_choice='auto')
        response = requests.post(endpoint+'/chat/completions', json=payload, timeout=1500)
        response.raise_for_status()
        raw = response.json()
        choice = raw['choices'][0]
        message = choice['message']
        trace.append({'request_sha256':digest_json(payload),'response':raw,'turn':turn})
        messages.append({k:v for k,v in message.items() if k in ('role','content','tool_calls','reasoning_content')})
        calls = message.get('tool_calls') or []
        if not calls: break
        tool_map = {t['function']['name']:t for t in tools}
        for call in calls:
            try:
                name = call['function']['name']
                args = call['function']['arguments']
                args = json.loads(args) if isinstance(args,str) else args
                if name not in tool_map or not validate_arguments(tool_map[name],args): raise ValueError('非法工具或参数')
                result = simulate(case,state,name,args)
            except (ValueError,KeyError,TypeError) as exc:
                errors.append(str(exc)); result = {'status':'error','message':str(exc)}
            messages.append({'role':'tool','tool_call_id':call['id'],'content':json.dumps(result,ensure_ascii=False)})
    return {'case_id':case['id'],'category':case['category'],'repeat_seed':seed,'variant':variant,
            'input_messages_sha256':digest_json(input_messages),'input_messages':input_messages,
            'messages':messages,'trace':trace,'state':state,'errors':errors,
            'elapsed_seconds':time.monotonic()-started,'semantic_review':'PENDING', 'simulation_only':bool(tools)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint',default='http://127.0.0.1:8092/v1')
    parser.add_argument('--variant', choices=('baseline','boundary','grounded-plan','tool-identity'),default='baseline')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--prepare-only',action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    tasks = cases()
    if args.variant == 'tool-identity': tasks = [t for t in tasks if t['category']=='tools']
    elif args.variant != 'baseline': tasks = [t for t in tasks if t['category']=='context']
    manifest = {'protocol_version':'route-probe-v2','variant':args.variant,'cases':tasks,'tools':tool_schemas(), 'seeds':[3407,3408],
                'source_hashes':{str(p.relative_to(ROOT.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                  (SOURCES/'tools/scriptwriter.py',SOURCES/'prompts/scriptwriter.yaml',Path(__file__).resolve(),ROOT/'benchmark/sparkbench/measurement.py')},
                'purpose':'精简协议能力诊断，非完整harness基准','blind_read':False}
    (args.output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    if args.prepare_only: return
    try:
        for case in tasks:
            for seed in (3407,3408):
                value = run_one(args.endpoint,case,seed,args.variant)
                path = args.output/f'{case["id"]}-seed-{seed}.json'
                path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
                print(json.dumps({'case':case['id'],'seed':seed,'seconds':round(value['elapsed_seconds'],1)},ensure_ascii=False),flush=True)
        (args.output/'terminal.json').write_text(json.dumps({'status':'COMPLETE','tasks':len(tasks)*2}),encoding='utf-8')
    except Exception as exc:
        (args.output/'terminal.json').write_text(json.dumps({'status':'FAILED','error':repr(exc)}),encoding='utf-8')
        raise


if __name__ == '__main__': main()
