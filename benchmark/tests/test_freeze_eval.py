from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmark"))
SCRIPT = ROOT / "benchmark" / "independent_eval" / "freeze_eval.py"
SPEC = importlib.util.spec_from_file_location("freeze_eval", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_public_only_validation_does_not_read_blind(tmp_path: Path, monkeypatch) -> None:
    out_root = tmp_path / "frozen"
    out_root.mkdir()
    (out_root / "dev.jsonl").write_text("{}\n", encoding="utf-8")
    (out_root / "manifest.json").write_text(
        json.dumps({"training_exclusion": {"project_ids": [], "overlap_with_eval": []}}),
        encoding="utf-8",
    )
    loaded: list[Path] = []
    monkeypatch.setattr(MODULE, "load_jsonl", lambda path: loaded.append(path) or [])
    monkeypatch.setattr(MODULE, "_validate_split_shape", lambda tasks, split: None)

    result = MODULE.validate_frozen_files(out_root, out_root / "manifest.json", splits=("dev",))

    assert result["status"] == "PASS"
    assert loaded == [out_root / "dev.jsonl"]
