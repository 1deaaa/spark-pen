"""SparkPen benchmark 与 SparkArc 真相源的契约层。

守护对象：
- SPARKARC_ROOT 定位必须基于文件存在性，不硬编码猜测。
- 真相源 sha256 快照写入 reports/contract_snapshot.json，供漂移审计。
- SparkArc 解析器（arc_parser / novel_parser / text_metrics）通过只读导入复用，
  严禁在本包内复制实现。
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parent.parent
PEN_ROOT = BENCH_ROOT.parent

# 相对 SPARKARC_ROOT 的真相源清单；benchmark 的 prompt 组装与解析复用这些文件。
TRUTH_SOURCES = [
    "server/agents/prompts/scriptwriter.yaml",
    "server/agents/prompts/quality_profiles/scriptwriter.yaml",
    "server/agents/prompt_preferences.py",
    "server/agents/agent_scriptwriter.py",
    "server/agents/project_context.py",
    "server/agents/story_terminology.py",
    "server/agents/scriptwriter_prewrite.py",
    "server/agents/tools/scriptwriter.py",
    "server/story/arc_parser.py",
    "server/story/novel_parser.py",
    "server/story/text_metrics.py",
    "server/ARC_AI_Format.arc",
]


def find_sparkarc_root() -> Path:
    """从本仓库向上寻找包含 server/agents/prompts/scriptwriter.yaml 的目录。"""
    for cand in [PEN_ROOT, *PEN_ROOT.parents]:
        if (cand / TRUTH_SOURCES[0]).is_file():
            return cand
    raise FileNotFoundError("无法定位 SPARKARC_ROOT：请检查嵌套布局或显式设置环境变量")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_contract_snapshot(out_dir: Path) -> dict:
    root = find_sparkarc_root()
    snap = {"sparkarc_root": str(root), "files": {}}
    for rel in TRUTH_SOURCES:
        p = root / rel
        snap["files"][rel] = {"exists": p.is_file(), "sha256": sha256_file(p) if p.is_file() else None}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "contract_snapshot.json").write_text(
        json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return snap


def import_sparkarc_story_modules():
    """把 SparkArc server 加入 sys.path 并导入正文解析真相源（只读复用）。"""
    root = find_sparkarc_root()
    server = str(root / "server")
    if server not in sys.path:
        sys.path.insert(0, server)
    from story.arc_parser import parse_arc  # noqa: F401
    from story.novel_parser import clean_novel_visible_text  # noqa: F401
    from story.text_metrics import count_story_body_chars  # noqa: F401

    import story.arc_parser as arc_parser
    import story.novel_parser as novel_parser
    import story.text_metrics as text_metrics

    return arc_parser, novel_parser, text_metrics
