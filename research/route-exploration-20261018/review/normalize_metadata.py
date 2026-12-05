"""把实际arXiv Atom解析结果转换为技能corpus输入，并保留身份核验。"""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
rows=[]
for name in ('arxiv-metadata.json','arxiv-metadata-extra.json'):
    data=json.loads((ROOT/name).read_text(encoding='utf-8'))
    assert data['returned']==len(data['entries'])
    for row in data['entries']:
        rows.append({'id':row['arxiv_id'],'title':row['title'],'published':row['published'],
                     'updated':row['updated'],'abstract':row['abstract'],'version':row['version']})
(ROOT/'arxiv-corpus-input.json').write_text(json.dumps({'papers':rows},ensure_ascii=False,indent=2),encoding='utf-8')
refs=json.loads((ROOT/'refs.json').read_text(encoding='utf-8'))
known={r['title']:r for r in rows}
report={'method':'arxiv官方Atom元数据逐项核验；非OpenAlex独立交叉核验',
        'openalex_script':'WSL脚本可运行，但OpenAlex HTTP429；有限等待后中止，未伪造通过',
        'results':[{'title':r['title'],'arxiv_id':known[r['title']]['id'],'status':'identity_verified'} for r in refs]}
(ROOT/'identity-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('官方arXiv身份核验',len(report['results']))
