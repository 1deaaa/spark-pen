"""记录人工核读后的相关性分层，不按引用量选择路线。"""
from pathlib import Path
import json

root=Path(__file__).resolve().parent
levels={
 '2601.05808':('evidence','4B/8B同基座SFT和SFT+RL实证；工具策略直接相关'),
 '2412.15280':('evidence','7B/8B事实冲突忠实性直接实证，2024保留机制相关性'),
 '2504.03601':('evidence','8B/32B轨迹行为克隆，混合数据和全参训练是重要混杂'),
 '2503.22828':('evidence','7B本单元规划与正文分离，人评直接贴近项目；RL成本高'),
 '2603.15061':('evidence','4B/8B写作训练实证，rubric+SFT+RL复合干预需拆解'),
 '2502.13358':('background','1B/3B是邻近尺寸，7B仅对照，不满足核心4–32B训练证据'),
 '2503.05244':('evidence','补读7B/8B写作SFT的24K/12K消融；评分同源性和规模迁移需单列'),
 '2506.00103':('background','32B奖励设计参考，成本不适合当前首轮')}
rows=json.loads((root/'corpus.json').read_text(encoding='utf-8'))
for row in rows:
    identity=row['ids']['arxiv']; role,reason=levels[identity]
    row['screening']={'status':'included','stage':'fulltext','reason':reason}
    row['fulltext']='fulltext'; row['role']=role
(root/'corpus.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print('全文核读相关性分层',len(rows))
