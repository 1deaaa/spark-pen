"""以已核验的标识符运行技能核验器，限制外网失败等待。"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if sys.platform == 'win32':
    import msvcrt
    import types

    def flock(fd, operation):
        fd = fd if isinstance(fd, int) else fd.fileno()
        position = os.lseek(fd, 0, os.SEEK_CUR)
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_LOCK if operation == 1 else msvcrt.LK_UNLCK, 1)
        finally:
            os.lseek(fd, position, os.SEEK_SET)

    compatibility = types.ModuleType('fcntl')
    compatibility.LOCK_EX = 1
    compatibility.LOCK_UN = 2
    compatibility.flock = flock
    sys.modules['fcntl'] = compatibility
    SKILL = Path.home() / '.agents/skills/literature-review/scripts'
else:
    SKILL = Path('/mnt/c/Users/AIDEA/.agents/skills/literature-review/scripts')
sys.path.insert(0, str(SKILL))
import http_client
http_client._LOCK_PREFIX = str(ROOT / '.crossdb-httpclient')
import verify_citations as verifier

metadata = []
for name in ('arxiv-metadata.json', 'arxiv-metadata-extra.json'):
    metadata.extend(json.loads((ROOT / name).read_text(encoding='utf-8'))['entries'])
refs = [{'title': row['title'], 'doi': '10.48550/arXiv.' + row['arxiv_id']}
        for row in metadata]
(ROOT / 'refs-with-identifiers.json').write_text(
    json.dumps(refs, ensure_ascii=False, indent=2), encoding='utf-8')
for client in (verifier._OPENALEX, verifier._EPMC, verifier._CROSSREF):
    client.max_retries = 0
    client.timeout = 8
results = []
for entry in verifier.parse_input(str(ROOT / 'refs-with-identifiers.json')):
    result = verifier.verify_one(entry)
    results.append(result)
    (ROOT / 'cross-database-verification.partial.json').write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False), flush=True)
report = {'results': results, 'verified': sum(r['status'] == 'verified' for r in results),
          'total': len(results), 'network_retries': 0,
          'method': '技能verify_citations原函数；仅限制网络重试和超时，不改变匹配或撤稿判定'}
(ROOT / 'cross-database-verification.json').write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(report, ensure_ascii=False, indent=2))
sys.exit(0 if report['verified'] == report['total'] else 1)
