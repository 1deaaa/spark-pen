"""输出待人工阅读稿和确定性诊断；不以词表判文学质量。"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from independent_eval.route_probe import cases
from sparkbench.validators import ngram_repeat_ratio


def visible(text):
    text=text or ''
    if '<think>' in text:
        if '</think>' not in text: return ''
        return text.split('</think>',1)[1].strip()
    return text.strip()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    args=parser.parse_args()
    expected={c['id']:c for c in cases()}
    records=[]
    for file in sorted(args.run.glob('*-seed-*.json')):
        row=json.loads(file.read_text(encoding='utf-8')); task=expected[row['case_id']]
        last=row['trace'][-1]['response']['choices'][0]
        text=visible(last['message'].get('content'))
        calls=[call for turn in row['trace'] for call in turn['response']['choices'][0]['message'].get('tool_calls',[])]
        record={'case':row['case_id'],'seed':row['repeat_seed'],'category':row['category'],
          'finish_reasons':[t['response']['choices'][0]['finish_reason'] for t in row['trace']],
          'completion_tokens':sum(t['response'].get('usage',{}).get('completion_tokens',0) for t in row['trace']),
          'visible_characters':len(text), 'calls':[c['function']['name'] for c in calls],
          'saved':bool(row['state']['saved']),'save_attempts':row['state']['save_attempts'],
          'protocol_errors':row['errors'],'body':text,'saved_text':row['state']['saved'],
          'semantic_checks':task['semantic_checks'],'semantic_pass':'PENDING'}
        record['visible_8gram_repeat']=round(ngram_repeat_ratio(text),4)
        record['hit_any_cap']='length' in record['finish_reasons']
        record['has_delivered_text']=bool(text or record['saved_text'])
        record['tool_round_limit_reached']=row['category']=='tools' and len(row['trace'])==6 and bool(last['message'].get('tool_calls'))
        if row['category']=='revision':
            record['exact_unchanged_boundaries']=text.startswith(task['before']+'\n\n') and text.endswith('\n\n'+task['after'])
            record['changed']=text!=task['original']
        records.append(record)
    (args.run/'review.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
    for row in records:
        print({k:v for k,v in row.items() if k not in ('body','saved_text','semantic_checks')})


if __name__=='__main__': main()
