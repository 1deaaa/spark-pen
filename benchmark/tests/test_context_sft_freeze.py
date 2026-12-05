"""冻结门不替主Agent判文学质量，也不放宽配额、原文与预算。"""

import copy
import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sft-data-gen"))
import freeze_context_sft as freeze


def rows():
    return [{"id": f"{pid}_u{i:02d}", "project_seed_id": pid, "workspace_mode": mode,
             "split": "train", "messages": [{"role": "assistant", "content": "测试原稿"}],
             "assembly": {"training_shape": {"full_tokens": 16384, "fits_window": True,
                "eos_supervised": True, "target_truncated": False}}}
            for pid, mode, _ in freeze.PROJECTS for i in range(1, 5)]


def replay():
    return [{"id": f"b1_{i}", "project_seed_id": "b1_project", "split": "train"} for i in range(32)]


def test_records_require_exact_ids_modes_and_window():
    new = rows()
    freeze.check_records(new, replay(), {"heldout"})
    for field, value in [("full_tokens", 16385), ("target_truncated", True), ("eos_supervised", False)]:
        changed = copy.deepcopy(new)
        changed[0]["assembly"]["training_shape"][field] = value
        with pytest.raises(ValueError, match="资格失败"):
            freeze.check_records(changed, replay(), set())
    with pytest.raises(ValueError, match="32个"):
        freeze.check_records(new[:-1] + [new[0]], replay(), set())
    with pytest.raises(ValueError, match="评测重叠"):
        freeze.check_records(new, replay(), {new[0]["project_seed_id"]})
    changed = copy.deepcopy(new)
    changed[0]["workspace_mode"] = "script"
    with pytest.raises(ValueError, match="配额不同"):
        freeze.check_records(changed, replay(), set())


def test_review_is_bound_to_fixed_real_targets_not_a_self_claim():
    new = rows()
    digest = hashlib.sha256("测试原稿".encode("utf-8")).hexdigest()
    review = {"reviewer_role": "main_agent", "batch_decision": "APPROVE",
              "samples": [{"id": f"{pid}_u02", "target_sha256": digest,
                           "notes": "测试审阅证据"} for pid, _, _ in freeze.PROJECTS]}
    freeze.check_review(review, new)
    new[1]["messages"][-1]["content"] = "后来改过的正文"
    with pytest.raises(ValueError, match="当前原稿不符"):
        freeze.check_review(review, new)
    review["reviewer_role"] = "teacher"
    with pytest.raises(ValueError, match="主Agent"):
        freeze.check_review(review, rows())


@pytest.mark.parametrize("gate_fails", [False, True])
def test_freeze_preserves_replay_bytes_and_never_signs_failed_gates(tmp_path, monkeypatch, gate_fails):
    monkeypatch.setattr(freeze, "ROOT", tmp_path)
    plan_dir = tmp_path / "plan"
    plan_dir.mkdir()
    (plan_dir / "plan.json").write_text("{}", encoding="utf-8")
    raw_replay = b"".join((json.dumps(row, indent=None) + "  \n").encode() for row in replay())
    (plan_dir / "b1-replay-32.jsonl").write_bytes(raw_replay)
    (plan_dir / "b1-replay-32-commissions.jsonl").write_bytes(b'{"id":"test"}  \n')
    (plan_dir / "length-policy.json").write_text("{}", encoding="utf-8")
    review = tmp_path / "review.json"
    review.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(freeze, "check_plan", lambda _: {"reserved_eval_projects": [], "recipe": {}})
    monkeypatch.setattr(freeze, "collect", lambda *_, **kwargs: (rows(), []))
    monkeypatch.setattr(freeze, "check_review", lambda *_, **kwargs: None)
    def fake_gate(argv, **kwargs):
        if "-o" in argv:
            destination = Path(argv[argv.index("-o") + 1])
            destination.write_text("\n".join(json.dumps({"verdict": "PASS"}) for _ in range(64)), encoding="utf-8")
        else:
            destination = Path(argv[argv.index("--out-json") + 1])
            destination.write_text(json.dumps({"status": "PASS", "summary": {
                "total": 64, "over_16384": int(gate_fails)}}), encoding="utf-8")
    monkeypatch.setattr(freeze.subprocess, "run", fake_gate)
    output = tmp_path / "artifacts/frozen"
    if gate_fails:
        with pytest.raises(ValueError, match="未通过"):
            freeze.freeze(plan_dir, [], review, output, tmp_path)
        assert not (output / "freeze.json").exists()
    else:
        manifest = freeze.freeze(plan_dir, [], review, output, tmp_path)
        assert manifest["total_rows"] == 64 and manifest["training_started"] is False
        combined = (output / "train-64.jsonl").read_bytes()
        assert combined.endswith(raw_replay)
        assert len(combined.splitlines()) == 64
        sentinel = output / "gate-0.log"
        sentinel.write_bytes(b"preserve previous evidence")
        with pytest.raises(ValueError, match="已存在"):
            freeze.freeze(plan_dir, [], review, output, tmp_path)
        assert sentinel.read_bytes() == b"preserve previous evidence"


def test_budget_subset_keeps_complete_projects_and_both_formats():
    new = [r for r in rows() if r["project_seed_id"] != "csft_train_script_history_003"]
    with pytest.raises(ValueError, match="32个"):
        freeze.check_records(new, replay(), set())
    freeze.check_records(new, replay(), set(), allow_budget_omission=True)
    with pytest.raises(ValueError):
        freeze.check_records(new[:-1], replay(), set(), allow_budget_omission=True)
    with pytest.raises(ValueError, match="各三个"):
        freeze.check_records([r for r in new if r["workspace_mode"] == "novel"], replay(), set(), allow_budget_omission=True)


def test_collect_keeps_24_records_closed_with_their_own_commissions(tmp_path):
    plan = tmp_path / "plan"
    plan.mkdir()
    (plan / "plan.json").write_text("{}", encoding="utf-8")
    outputs = []
    for lane in range(3):
        output = tmp_path / f"lane{lane}"
        output.mkdir()
        outputs.append(output)
        projects = {}
        for pid, mode, _ in freeze.PROJECTS[lane::3]:
            directory = output / pid
            directory.mkdir()
            if "history" in pid:
                projects[pid] = {"status": "REJECTED", "error": "完整序列超过16K资格：mock", "units": {}}
                (directory / "unit-training-shape.json").write_text(json.dumps({"fits_window": False,
                    "full_tokens": 16385}), encoding="utf-8")
            elif "fantasy" in pid:
                log = directory / "error.log"
                log.write_text(json.dumps({"event": "result", "result": {"status": "ERROR",
                    "error": "content safety filters: copyrighted works"}}), encoding="utf-8")
                projects[pid] = {"status": "QUARANTINED_SOURCE_SAFETY", "source_safety_log": str(log), "units": {}}
            else:
                chosen = [r for r in rows() if r["project_seed_id"] == pid]
                projects[pid] = {"status": "ASSEMBLED_NOT_REVIEWED", "units": {r["id"]: {} for r in chosen}}
                (directory / "assembled.jsonl").write_bytes(freeze.jsonl_bytes(chosen))
                (directory / "commissions.jsonl").write_bytes(freeze.jsonl_bytes([{"id": r["id"]} for r in chosen]))
        (output / "state.json").write_text(json.dumps({"plan_sha256": freeze.sha256_file(plan / "plan.json"),
            "status": "PARTIAL_REJECTED_PROJECTS", "projects": projects}), encoding="utf-8")
    with pytest.raises(ValueError):
        freeze.collect(plan, outputs)
    new, commissions = freeze.collect(plan, outputs, allow_budget_omission=True, allow_source_safety_omission=True)
    assert len(new) == len(commissions) == 24
    assert {r["id"] for r in new} == {r["id"] for r in commissions}
