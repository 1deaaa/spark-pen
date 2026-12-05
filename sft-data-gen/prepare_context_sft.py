"""准备有界方向批的配置及原样 B1 回放，不生成正文或启动训练。"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from length_policy import CONTEXT_MIN_CHARS, CONTEXT_SOFT
from context_training_budget import HISTORY_PROFILE, HISTORY_TOKENS

ROOT = Path(__file__).resolve().parent.parent
SFT = ROOT / "sft-data-gen"
B1_DATA_SHA = "acab25ebe4b52faa4748974f13c151be06aff75d6acb25188bef4b2efd118d5f"
B1_COMMISSIONS_SHA = "73e28af1518d61c19f719ac0f87118559be44c1455f3d91d26d28fe3d99ed8ef"
PROJECTS = (
    ("csft_train_novel_maritime_001", "novel", "港口职业与家庭关系"),
    ("csft_train_novel_mountain_002", "novel", "山村公共事务"),
    ("csft_train_novel_fantasy_003", "novel", "低魔幻想与物件代价"),
    ("csft_train_novel_future_004", "novel", "近未来救援"),
    ("csft_train_script_museum_001", "script", "博物馆职业悬疑"),
    ("csft_train_script_family_002", "script", "家庭代际关系"),
    ("csft_train_script_history_003", "script", "历史驿路"),
    ("csft_train_script_comedy_004", "script", "社区轻喜剧"),
)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def prepare(output: Path) -> dict:
    if output.exists():
        raise ValueError("拒绝覆盖已有方向批准备包")
    source = ROOT / ".tmp/b1-20260914/retries/attempt-011"
    raw = (source / "b1-combined-32.jsonl").read_bytes()
    commissions = (source / "b1-combined-32-commissions.jsonl").read_bytes()
    if digest(raw) != B1_DATA_SHA or digest(commissions) != B1_COMMISSIONS_SHA:
        raise ValueError("回放数据与真实 B1 云端 gate 身份不同")
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    cr = [json.loads(line) for line in commissions.splitlines() if line.strip()]
    if len(rows) != 32 or {r["id"] for r in rows} != {r["id"] for r in cr}:
        raise ValueError("B1 回放与委任未闭合")
    eval_cases = json.loads((ROOT / "benchmark/tasks/context_creation_v1/cases.json").read_text(encoding="utf-8"))
    reserved = {c["id"] for c in eval_cases}
    train_ids = {p[0] for p in PROJECTS} | {r["project_seed_id"] for r in rows}
    if train_ids & reserved:
        raise ValueError("训练与新评测项目重叠")
    output.mkdir(parents=True)
    (output / "b1-replay-32.jsonl").write_bytes(raw)
    (output / "b1-replay-32-commissions.jsonl").write_bytes(commissions)
    soft_ids = [f"{pid}_u{ordinal:02d}" for pid, _mode, _category in PROJECTS for ordinal in range(1, 5)]
    if set(soft_ids) & {row["id"] for row in rows}:
        raise ValueError("新策略ID与B1回放重叠")
    (output / "length-policy.json").write_text(json.dumps({
        "schema_version": "sparkpen-length-policy-v1", "context_soft_ids": soft_ids,
        "status": "FROZEN_BEFORE_NEW_TEXT", "scope": "仅本轮32条新委任；实际委任ID必须逐条闭合",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    configs = [{"project_seed_id": pid, "workspace_mode": mode, "category": category,
                "story_unit_count": 4, "target_chars": [1800, 2600, 2600, 3600],
                "author_entry": "v3", "label_recipe": "final_only_v1",
                "capture_specialized_messages": True,
                "length_policy": CONTEXT_SOFT,
                "history_selection": HISTORY_PROFILE,
                "seed_prompt": "prompts/context_conditioned_seed_v1.md",
                "data_prompt": "prompts/context_conditioned_author_v1.md"} for pid, mode, category in PROJECTS]
    for cfg in configs:
        (output / (cfg["project_seed_id"] + ".config.json")).write_text(
            json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {"schema_version": "sparkpen-context-sft-plan-v1", "status": "PLANNED_NOT_TRAIN_READY",
        "planned_new_rows": 32, "replay_rows": 32, "planned_total": 64, "new_rows_generated": 0,
        "replay_data_sha256": B1_DATA_SHA, "replay_commissions_sha256": B1_COMMISSIONS_SHA,
        "replay_preserved_verbatim": True, "reserved_eval_projects": sorted(reserved),
        "required_eval_package": "artifacts/context-creation-20261018/captured-v2-package",
        "length_policy_manifest": str(output / "length-policy.json"),
        "history_policy": {"profile": HISTORY_PROFILE, "max_history_tokens": HISTORY_TOKENS,
                           "full_sources_preserved": True, "selection_disclosed_before_generation": True,
                           "all_other_context_fields_preserved": True},
        "project_configs": configs,
        "recipe": {"base": "untrained Qwopus3.5-9B-v3", "load_in_8bit": True, "lora_r": 16,
                   "lora_alpha": 16, "label_recipe": "final_only_v1", "optimizer": "AdamW8bit",
                   "gradient_checkpointing": "standard", "max_seq_length": 16384, "batch_size": 1,
                   "seed": 3407, "learning_rate": 1e-4, "steps": 64, "epochs": 1, "checkpoint_every": 32,
                   "resume_adapter": None},
        "blocking_items": ["AGY 地区/工具 schema 上游故障",
                           "32 条新正文及独立审计",
                           "完整64条token/mask/EOS与冻结校验"],
        "length_audit": {"new_policy": CONTEXT_SOFT, "minimum_body_chars": CONTEXT_MIN_CHARS,
                         "target_is_soft": True, "upper_character_limit": None,
                         "replay_policy": "frozen_window_v1",
                         "mixed_batch_requires_external_context_soft_ids": True},
        "blind_read": False, "autodl_required_now": False}
    (output / "plan.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.output)
    print(json.dumps({k: result[k] for k in ("status", "replay_rows", "new_rows_generated", "autodl_required_now")}, ensure_ascii=False))
