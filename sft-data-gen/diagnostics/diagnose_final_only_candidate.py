"""对一条 final_only_v1 候选执行只读的端到端诊断。

报告同时记录原稿硬审计、严格 data_audit、真实 tokenizer mask/EOS、候选计数，
并把投影消息与冻结 Scriptwriter 输入重新渲染的消息逐字对照。脚本只加载本地
tokenizer，不加载模型权重、不执行 CUDA，也不修改候选或输入包。
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve()
SFT_ROOT = HERE.parents[1]
PEN_ROOT = SFT_ROOT.parent
BENCH_ROOT = PEN_ROOT / "benchmark"
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))
if str(SFT_ROOT) not in sys.path:
    sys.path.insert(0, str(SFT_ROOT))

from assemble_w200_v2 import load_project_task  # noqa: E402
from raw_candidate_audit import audit_candidate  # noqa: E402
from sparkarc_scriptwriter_context import load_frozen_inputs  # noqa: E402
from sparkbench.prompts import build_messages  # noqa: E402
from sparkbench.contract import import_sparkarc_story_modules  # noqa: E402
from data_audit import audit_record  # noqa: E402


def _load_labels_module() -> Any:
    path = SFT_ROOT / "final_only_labels.py"
    spec = importlib.util.spec_from_file_location("sparkpen_final_only_candidate_labels", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载标注模块：{path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON 根对象不是对象：{path}")
    return value


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"JSONL 行不是对象：{path}")
            rows.append(value)
    return rows


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _load_commission(run_manifest: dict[str, Any], package: dict[str, Any]) -> dict[str, Any]:
    path = Path(str(run_manifest.get("effective_commissions") or ""))
    if path.is_file():
        rows = _read_jsonl(path)
        if len(rows) == 1:
            return rows[0]
    commission = package.get("commission")
    if not isinstance(commission, dict):
        raise ValueError("无法定位单条 commission")
    return commission


def _source_equivalence(run_manifest: dict[str, Any], commission: dict[str, Any], package: dict[str, Any]) -> dict[str, Any]:
    source = Path(str(run_manifest.get("scriptwriter_inputs_source") or ""))
    if not source.is_file():
        return {"status": "REJECT", "reason": "frozen_inputs_missing", "path": str(source)}
    frozen = load_frozen_inputs(source)
    commission_id = str(commission.get("id") or "")
    row = frozen.get(commission_id)
    if row is None:
        return {"status": "REJECT", "reason": "frozen_input_commission_missing", "path": str(source)}
    task = load_project_task(
        {"project_seed_id": commission["project_seed_id"], "candidate_dir": "workspace/candidates"},
        commission,
        {commission_id: row},
    )
    rendered = build_messages(task)
    projected = package.get("messages")
    equal = rendered == projected
    return {
        "status": "PASS" if equal else "REJECT",
        "messages_equal": equal,
        "frozen_inputs": str(source),
        "renderer": "benchmark.sparkbench.prompts.build_messages",
        "rendered_roles": [item.get("role") for item in rendered],
        "projected_roles": [item.get("role") for item in projected or []],
        "projected_system_sha256": _sha256_bytes(str((projected or [{}, {}])[0].get("content") or "").encode("utf-8"))
        if projected else None,
        "rendered_system_sha256": _sha256_bytes(str((rendered or [{}, {}])[0].get("content") or "").encode("utf-8"))
        if rendered else None,
        "projected_user_sha256": _sha256_bytes(str((projected or [{}, {}])[1].get("content") or "").encode("utf-8"))
        if len(projected or []) > 1 else None,
        "rendered_user_sha256": _sha256_bytes(str((rendered or [{}, {}])[1].get("content") or "").encode("utf-8"))
        if len(rendered) > 1 else None,
    }


def diagnose(args: argparse.Namespace) -> dict[str, Any]:
    run_manifest = _read_json(args.run_manifest)
    package_root = Path(str(run_manifest["specialized_input_view"]))
    package = _read_json(package_root / "messages.json")
    commission = _load_commission(run_manifest, package)
    candidate = args.candidate.resolve()
    candidate_dir = candidate.parent
    recipe = str(run_manifest.get("label_recipe") or "")
    if recipe != "final_only_v1":
        raise ValueError(f"运行清单不是 final_only_v1：{recipe!r}")
    if str(run_manifest.get("commission_filter_id") or "") != str(commission.get("id") or ""):
        raise ValueError("运行清单 commission_filter_id 与 commission 不一致")

    files = sorted(path for path in candidate_dir.rglob("*") if path.is_file())
    expected_name = str((package.get("output") or {}).get("expected_filename") or candidate.name)
    candidate_count = {
        "expected_filename": expected_name,
        "actual_files": [str(path.relative_to(candidate_dir)) for path in files],
        "count": len(files),
        "exactly_one_expected": len(files) == 1 and files[0].name == expected_name and files[0] == candidate,
    }
    if not candidate.is_file():
        raise FileNotFoundError(f"候选不存在：{candidate}")
    raw = candidate.read_text(encoding="utf-8")
    target = int(commission["target_chars"])
    min_chars = max(1, int(target * 0.70))
    raw_verdict = audit_candidate(
        candidate,
        commission,
        min_chars=min_chars,
        window=0.30,
        allow_over_target=True,
        max_think_chars=800,
        label_recipe=recipe,
    )

    oracle = {}
    oracle_path = args.oracle.resolve() if args.oracle else None
    if oracle_path and oracle_path.is_file():
        oracle_rows = _read_jsonl(oracle_path)
        oracle = next((row for row in oracle_rows if str(row.get("id")) == str(commission.get("id"))), {})
    record = {
        "id": commission["id"],
        "workspace_mode": commission.get("mode"),
        "task_family_primary": commission.get("family") or "specialized_story_unit_write",
        "modality": "specialized",
        "label_recipe": recipe,
        "tools": [],
        "messages": [*(package.get("messages") or []), {"role": "assistant", "content": raw}],
        "length_spec": {
            "explicit_target_chars": target,
            "actual": None,
        },
        "oracle": oracle,
        "quality": {"human_reviewed": False, "judge_votes": []},
    }
    _arc, _novel, metrics = import_sparkarc_story_modules()
    fmt = "novel" if commission.get("mode") == "novel" else "arc"
    record["length_spec"]["actual"] = metrics.count_story_body_chars(raw, fmt)
    strict_verdict = audit_record(
        record,
        window=0.30,
        min_chars=min_chars,
        allow_over_target=False,
        label_recipe=recipe,
    )

    if args.source_report:
        source_payload = _read_json(args.source_report)
        source = source_payload.get("source_equivalence") or source_payload
    else:
        source = _source_equivalence(run_manifest, commission, package)

    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(args.tokenizer), local_files_only=True)
    labels = _load_labels_module()
    try:
        input_ids, mask, stats = labels.final_only_v1_labels(tokenizer, record["messages"])
    except labels.FinalOnlyLabelError as exc:
        # 标签器是 fail-closed 的；保留原始拒绝码和异常文本，不能让诊断证据丢失。
        token_verdict = {
            "status": "REJECT",
            "mask_status": "FAILED",
            "error_type": type(exc).__name__,
            "error_code": exc.code,
            "error_detail": exc.detail,
            "error": str(exc),
            "weights_loaded": False,
            "gpu_used": False,
            "no_think_in_candidate": "<think>" not in raw and "</think>" not in raw,
        }
    else:
        eos_index = int(stats["eos_token_index"])
        token_verdict = {
            "status": "PASS",
            "mask_status": "PASS",
            **stats,
            "input_ids_count": len(input_ids),
            "labels_count": len(mask),
            "eos_token_id": int(tokenizer.eos_token_id),
            "eos_label": mask[eos_index],
            "lengths_equal": len(input_ids) == len(mask),
            "body_fully_supervised": stats["body_tokens"] == stats["supervised_body_tokens"],
            "no_think_in_candidate": "<think>" not in raw and "</think>" not in raw,
        }
    status = (
        "PASS"
        if raw_verdict["verdict"] == "PASS"
        and strict_verdict["verdict"] == "PASS"
        and token_verdict.get("status") == "PASS"
        and token_verdict.get("template_verified")
        and token_verdict.get("eos_in_supervision")
        and token_verdict.get("body_fully_supervised")
        and candidate_count["exactly_one_expected"]
        and source["status"] == "PASS"
        else "REJECT"
    )
    return {
        "status": status,
        "recipe": recipe,
        "weights_loaded": False,
        "gpu_used": False,
        "run_manifest": str(args.run_manifest.resolve()),
        "candidate": str(candidate),
        "commission": commission,
        "candidate_sha256": _sha256_file(candidate),
        "candidate_count": candidate_count,
        "raw_candidate_audit": raw_verdict,
        "strict_data_audit": strict_verdict,
        "token_labels": token_verdict,
        "source_equivalence": source,
    }


def diagnose_source_only(args: argparse.Namespace) -> dict[str, Any]:
    """只在具备 SparkArc 服务端依赖的解释器中核对 renderer 同源性。"""
    run_manifest = _read_json(args.run_manifest)
    package_root = Path(str(run_manifest["specialized_input_view"]))
    package = _read_json(package_root / "messages.json")
    commission = _load_commission(run_manifest, package)
    source = _source_equivalence(run_manifest, commission, package)
    return {
        "status": source["status"],
        "recipe": str(run_manifest.get("label_recipe") or ""),
        "weights_loaded": False,
        "gpu_used": False,
        "run_manifest": str(args.run_manifest.resolve()),
        "commission_id": commission.get("id"),
        "source_equivalence": source,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="诊断一条 final_only_v1 候选")
    parser.add_argument("--run-manifest", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, default=Path(r"D:\unsloth-workspace\models\qwopus-v3"))
    parser.add_argument("--oracle", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--source-report",
        type=Path,
        default=None,
        help="已由具备服务端依赖的解释器生成的同源性报告；提供后不重复导入服务端。",
    )
    parser.add_argument(
        "--source-only",
        action="store_true",
        help="只核对冻结输入与 renderer 同源性，不加载 tokenizer。",
    )
    args = parser.parse_args()
    result = diagnose_source_only(args) if args.source_only else diagnose(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
