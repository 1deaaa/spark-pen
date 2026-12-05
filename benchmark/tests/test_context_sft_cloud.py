"""云端入口只接受原样冻结配方，不夹带评测、下载或续训。"""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("context_cloud", ROOT / "autodl/run_context_sft64.py")
cloud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cloud)


def test_cloud_commands_keep_frozen_recipe_and_no_eval_or_merge(tmp_path):
    prelaunch, launch = cloud.commands(tmp_path / "freeze", tmp_path / "model", tmp_path / "out")
    assert "prelaunch" in prelaunch and "launch" in launch and "--execute" in launch
    for argv in (prelaunch, launch):
        for flag, value in {"--max-seq-length": "16384", "--steps": "64", "--epochs": "1",
                            "--batch-size": "1", "--checkpoint-every": "32", "--learning-rate": "1e-4"}.items():
            assert argv[argv.index(flag) + 1] == value
        assert "--context-soft-ids" in argv and "--skip-merge" in argv
        assert "--eval-data" not in argv and "--resume-adapter" not in argv


@pytest.mark.parametrize("new_count", [28, 32])
def test_cloud_verifies_actual_replay_bytes_and_all_file_hashes(tmp_path, new_count):
    total = new_count + 32
    data_name, commissions_name = f"train-{total}.jsonl", f"commissions-{total}.jsonl"
    new = b"".join((json.dumps({"id": f"new_{i}"}) + "\n").encode() for i in range(new_count))
    replay = b"".join((json.dumps({"id": f"old_{i}"}) + "  \n").encode() for i in range(32))
    for name in (data_name, commissions_name):
        (tmp_path / name).write_bytes(new + replay)
    for name in ("length-policy.json", "main-review.json", "data-audit.jsonl"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    (tmp_path / "context-preflight.json").write_text(json.dumps({"status": "PASS", "summary": {
        "total": total, "over_16384": 0}}), encoding="utf-8")
    manifest = {"status": "CANDIDATE_FROZEN_NOT_ACCEPTED", "new_rows": new_count, "replay_rows": 32,
        "total_rows": total, "data_file": data_name, "commissions_file": commissions_name,
        "omission_policy": "whole_project_16k_budget_only" if total < 64 else "none",
        "replay_bytes_preserved": True, "training_started": False,
        "recipe": {**cloud.RECIPE, "steps": total}, "replay_data_sha256": cloud.hashlib.sha256(replay).hexdigest(),
        "replay_commissions_sha256": cloud.hashlib.sha256(replay).hexdigest(),
        "files": {p.name: cloud.digest(p) for p in tmp_path.iterdir()}}
    (tmp_path / "freeze.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert cloud.verify(tmp_path)["total_rows"] == total
    (tmp_path / data_name).write_bytes(new + replay.replace(b"  \n", b"\n"))
    with pytest.raises(ValueError, match="身份漂移"):
        cloud.verify(tmp_path)
    manifest["files"][data_name] = cloud.digest(tmp_path / data_name)
    (tmp_path / "freeze.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="逐字"):
        cloud.verify(tmp_path)
