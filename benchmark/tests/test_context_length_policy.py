"""新方向批的软篇幅资格显式启用，历史资格和正文协议不变。"""

import json
import sys
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sft-data-gen"))
from length_policy import CONTEXT_SOFT, FROZEN_WINDOW, load_context_soft_ids
from data_audit import audit_record
from raw_candidate_audit import audit_candidate


def record(body_chars):
    return {"id": "new_one", "workspace_mode": "novel",
            "task_family_primary": "specialized_story_unit_write", "length_policy": CONTEXT_SOFT,
            "label_recipe": "final_only_v1", "tools": [],
            "length_spec": {"explicit_target_chars": 3600, "actual": body_chars},
            "messages": [{"role": "system", "content": "测试协议"},
                         {"role": "user", "content": "完成当前单元"},
                         {"role": "assistant", "content": "<conception>完成单元。</conception>\n" + "字" * body_chars}]}


@pytest.mark.parametrize("chars,passed", [(799, False), (800, True), (1400, True), (5000, True)])
def test_raw_and_assembled_soft_policy_share_floor_and_record_true_deviation(tmp_path, chars, passed):
    row = record(chars)
    path = tmp_path / "new_one.md"
    path.write_text(row["messages"][-1]["content"], encoding="utf-8")
    raw = audit_candidate(path, {"id": "new_one", "mode": "novel", "target_chars": 3600},
                          min_chars=1, window=.3, allow_over_target=False, max_think_chars=800,
                          label_recipe="final_only_v1", length_policy=CONTEXT_SOFT)
    assembled = audit_record(row, window=.3, label_recipe="final_only_v1", length_policy=CONTEXT_SOFT)
    for verdict in (raw, assembled):
        assert (verdict["verdict"] == "PASS") == passed
        assert verdict["minimum_chars"] == 800
        assert verdict["measured_chars"] == chars
        assert not any(r.startswith("length_out_of_window") for r in verdict["reasons"])


def test_record_cannot_enable_soft_policy_itself_or_disable_other_gates():
    row = record(5000)
    frozen = audit_record(row, window=.3, label_recipe="final_only_v1")
    assert frozen["verdict"] == "REJECT"
    assert "length_policy_mismatch" in frozen["reasons"]
    assert any(r.startswith("length_out_of_window") for r in frozen["reasons"])
    row["messages"][-1]["content"] += "<think>不合法</think>"
    result = audit_record(row, window=.3, label_recipe="final_only_v1", length_policy=CONTEXT_SOFT)
    assert result["verdict"] == "REJECT"


@pytest.mark.parametrize("ids", [["new_one", "new_one"], ["unknown"], [], [1]])
def test_external_id_list_rejects_ambiguous_or_unknown_ids(tmp_path, ids):
    path = tmp_path / "policy.json"
    path.write_text(json.dumps({"schema_version": "sparkpen-length-policy-v1", "context_soft_ids": ids}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_context_soft_ids(path, {"new_one", "replay_one"})


def test_external_id_list_selects_only_new_rows(tmp_path):
    path = tmp_path / "policy.json"
    path.write_text(json.dumps({"schema_version": "sparkpen-length-policy-v1", "context_soft_ids": ["new_one"]}), encoding="utf-8")
    assert load_context_soft_ids(path, {"new_one", "replay_one"}) == {"new_one"}
    assert load_context_soft_ids(None, {"new_one"}) == set()
    row = record(3600)
    del row["length_policy"]
    assert audit_record(row, window=.3, label_recipe="final_only_v1")["length_policy"] == FROZEN_WINDOW


def test_cli_mixed_batch_preserves_replay_window_and_requires_explicit_ids(tmp_path):
    new = record(5000)
    replay = record(5000)
    replay["id"] = "replay_one"
    del replay["length_policy"]
    data = tmp_path / "data.jsonl"
    commissions = tmp_path / "commissions.jsonl"
    policy = tmp_path / "policy.json"
    output = tmp_path / "audit.jsonl"
    data.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in (new, replay)), encoding="utf-8")
    commissions.write_text("\n".join(json.dumps({"id": r["id"], "target_chars": 3600}) for r in (new, replay)), encoding="utf-8")
    policy.write_text(json.dumps({"schema_version": "sparkpen-length-policy-v1", "context_soft_ids": ["new_one"]}), encoding="utf-8")
    result = subprocess.run([sys.executable, str(ROOT / "sft-data-gen/data_audit.py"), str(data),
                             "--commissions", str(commissions), "--context-soft-ids", str(policy),
                             "--label-recipe", "final_only_v1", "-o", str(output)], capture_output=True, text=True)
    assert result.returncode == 1, result.stderr
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["verdict"] == "PASS"
    assert rows[1]["verdict"] == "REJECT"
    assert "length_out_of_window:39%" in rows[1]["reasons"]
