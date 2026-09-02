"""审计小说候选是否越过当前单元的精确事实边界。

本脚本只处理可机器确定的事实泄漏：未授权的数字/计量表达、专名、
设备参数和证据强度升级。它不判断文学好坏，也不把词频当作文学质量。
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


THINK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)
CONCEPTION_RE = re.compile(r"<conception>[\s\S]*?</conception>", re.IGNORECASE)


# 这些规则只针对本轮五个资格样本中的高置信越界；未知的普通数量词不自动
# 判为失败，避免把文学表达误当成事实错误。允许值仍由 oracle 与白名单决定。
POLICIES: dict[str, dict[str, object]] = {
    "sparkpen_pilot_novel_001": {
        "allowed_arabic": {"2011", "4.2"},
        "forbidden": [
            r"(?:三点五|四点|五点|六点|七点|八点|九点|十点)米",
            r"(?:一|两|三|四|五|六|七|八|九|十|几十|几百|几个)米(?:多高)?",
            r"(?:十五|十几|几十|几百|几个亿)(?:公斤|千克|斤|台|辆|名|人|号|米|公分|毫米)",
            r"PL[-－]\d",
            r"pH\s*[0-9一二三四五六七八九十点]",
            r"温度[^。]{0,12}(?:[0-9一二三四五六七八九十点]+度|零下)",
            r"《[^》]+》(?:第[一二三四五六七八九十百]+条|[0-9]+条)",
        ],
    },
    "sparkpen_pilot_novel_002": {
        "allowed_arabic": {"23", "18.4", "40", "412", "58", "60", "7", "3", "1998", "2002"},
        "forbidden": [
            r"二氯甲烷|正己烷|硅氧烷",
            r"(?:二百八十一|三百五十五|七十四|五十至六百|二百八十|五十|七十|二百三十|三十)\s*(?:质量单位|摄氏度|电子伏特|皮安|分钟|毫升|克|帕斯卡|比)",
            r"四重裂分",
            r"(?:同一物理实体|同一批次|唯一来源|排他认定|完整责任链)",
            r"沈廷章|方兆安",
        ],
    },
    "sparkpen_pilot_novel_003": {
        "allowed_arabic": {"2001", "019", "34", "49"},
        "forbidden": [
            r"B[-－]?04",
            r"3382714|座机号码[^。]{0,20}\d",
            r"(?:两百|二百|八十|三米|两米|半分钟|三层|十六页|几十|几百)(?:米|分钟|层|页|年|天)?",
            r"证明该座机|长期离线|物理拔除|局端交换机",
            r"既然方兆安[^。]{0,30}(?:切除|剔除|抽走)",
            r"方兆安[^。]{0,20}(?:亲自|本人)[^。]{0,20}(?:切|撕|拿走)",
        ],
    },
    "sparkpen_pilot_novel_004": {
        "allowed_arabic": {"7", "5.1"},
        "forbidden": [
            r"(?:一|两|三|四|四点五|五|六|七|八|九|十)米(?:深度|长|处|处的|多高)?",
            r"(?:一|两|三|四|五|六|七|八|九|十|几十|几百|上百)(?:立方米|米长|毫米|厘米|层|名|人|台|辆|分钟|小时|万元|万|十分钟)",
            r"(?:小陈|监理工程师以外的新增姓名)",
            r"《[^》]+》(?:第[一二三四五六七八九十百]+条|[0-9]+条)",
            r"大型工业防腐容器(?!碎屑)|完整铁罐|储罐数量",
            r"沈初|警方|联合调查组",
        ],
    },
    "sparkpen_pilot_novel_005": {
        "allowed_arabic": {"1420", "1580", "1630", "0.994"},
        "forbidden": [
            r"2001|二〇〇一|二○○一|019|平环案字",
            r"(?:五点一米|六毫米|三层|五十微米|零点一七|三十秒|五次|八毫米|一米二|六位|两张|三点五英寸|十年)",
            r"激光波长|预热|积分时间|最小二乘法|同一批次|同一个物理实体|绝对闭环|完全闭环|排他认定",
            r"陆敬明|方兆安|警方|责任人|完整案情",
        ],
    },
}


STYLE_FLAGS = [
    r"空气(?:仿佛|似乎)凝固",
    r"时间(?:仿佛|似乎)静止",
    r"如同一把利刃|如同一截僵立|冰冷而决绝|无可辩驳|不容置疑",
    r"深刻意识到|终于明白|所有线索在此刻汇合|在这一瞬间",
    r"这意味着|这证明了|证明了",
]


def body_from_raw(raw: str) -> str:
    """去除规划标签，返回可见正文区。"""
    body = CONCEPTION_RE.sub("", raw, count=1)
    body = THINK_RE.sub("", body, count=1)
    return body.strip()


def find_arabic_tokens(text: str) -> list[str]:
    return re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?", text)


def audit_file(path: Path, commission: dict) -> dict:
    sample_id = str(commission.get("id") or "")
    policy = POLICIES.get(sample_id, {})
    raw = path.read_text(encoding="utf-8") if path.is_file() else ""
    body = body_from_raw(raw)
    violations: list[str] = []
    warnings: list[str] = []

    if not path.is_file():
        violations.append("candidate_missing")
    allowed_arabic = set(policy.get("allowed_arabic", set()))
    for token in sorted(set(find_arabic_tokens(body))):
        if token not in allowed_arabic:
            violations.append(f"unlisted_arabic:{token}")

    for pattern in policy.get("forbidden", []):
        for match in sorted(set(re.findall(pattern, body))):
            violations.append(f"forbidden:{match}")

    for pattern in STYLE_FLAGS:
        if re.search(pattern, body):
            warnings.append(f"style_flag:{pattern}")

    return {
        "id": sample_id,
        "path": str(path),
        "verdict": "PASS" if not violations else "REJECT",
        "violations": sorted(set(violations)),
        "style_warnings": sorted(set(warnings)),
    }


def load_commissions(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="审计候选正文的事实白名单边界")
    parser.add_argument("candidate_dir", type=Path)
    parser.add_argument("--commissions", type=Path, required=True)
    parser.add_argument("-o", "--out", type=Path)
    args = parser.parse_args()

    rows = []
    for commission in load_commissions(args.commissions):
        suffix = ".md" if commission.get("mode") == "novel" else ".arc"
        path = args.candidate_dir / f"{commission['id']}{suffix}"
        rows.append(audit_file(path, commission))

    for row in rows:
        details = "; ".join(row["violations"])
        warning_text = f" warnings={len(row['style_warnings'])}" if row["style_warnings"] else ""
        print(f"[{row['verdict']}] {row['id']} violations={len(row['violations'])}{warning_text} {details}")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
            encoding="utf-8",
        )

    passed = sum(row["verdict"] == "PASS" for row in rows)
    print(f"事实白名单审计汇总：{passed}/{len(rows)} 通过")
    raise SystemExit(0 if passed == len(rows) else 1)


if __name__ == "__main__":
    main()
