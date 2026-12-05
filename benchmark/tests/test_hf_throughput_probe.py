"""无 GPU 验证吞吐探针的独立失败、证据保存与终态。"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
BASH = shutil.which("bash")
if os.name == "nt":
    BASH = "C:/Program Files/Git/bin/bash.exe"


@pytest.mark.parametrize("failed_dtype", ["bf16", "int8", "none"])
def test_probe_preserves_both_precision_outcomes(tmp_path, failed_dtype):
    if not BASH or not Path(BASH).is_file():
        pytest.skip("需要 Bash 执行脚本契约测试")
    shim = tmp_path / "fake_runtime.py"
    shim.write_text('''import json
import os
from pathlib import Path
import sys
if sys.argv[1] == '-':
    sys.argv = sys.argv[1:]
    exec(compile(sys.stdin.read(), '<probe-inline>', 'exec'))
else:
    args = sys.argv
    dtype = args[args.index('--eval-weight-dtype') + 1]
    if dtype == os.environ['SPARKPEN_TEST_FAILURE']:
        raise SystemExit(2)
    out = Path(args[args.index('--run-dir') + 1]) / 'eval'
    out.mkdir(parents=True)
    rows = [{'task_id': suffix, 'generation_elapsed_seconds': 10,
             'first_token_seconds': 2, 'completion_tokens': 256,
             'memory': {'peak_allocated': 123}, 'actual_seed': 499733964}
            for suffix in ('cold', 'warm')]
    (out / 'baseline_generations.jsonl').write_text(
        ''.join(json.dumps(row) + '\\n' for row in rows))
''', encoding="utf-8")
    wrapper = tmp_path / "fake-python.sh"
    wrapper.write_text('#!/usr/bin/env bash\nexec "$SPARKPEN_TEST_PYTHON" "$SPARKPEN_TEST_SHIM" "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
    out = tmp_path / "out"
    env = {**os.environ,
        "SPARKPEN_REPO": ROOT.as_posix(),
        "SPARKPEN_PROBE_TASKS": (ROOT / "artifacts/measurement-review-20261003/m1-package/tasks.jsonl").as_posix(),
        "SPARKPEN_OUTPUT": out.as_posix(),
        "SPARKPEN_PYTHON": wrapper.as_posix(),
        "SPARKPEN_TEST_PYTHON": Path(sys.executable).as_posix(),
        "SPARKPEN_TEST_SHIM": shim.as_posix(),
        "SPARKPEN_TEST_FAILURE": failed_dtype,
    }
    if not Path(env["SPARKPEN_PROBE_TASKS"]).is_file():
        pytest.skip("本地冻结输入未提供，不联网获取")
    result = subprocess.run([BASH, (ROOT / "autodl/run_hf_throughput_probe.sh").as_posix()],
        env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == (0 if failed_dtype == "none" else 1), result.stderr
    assert (out / "terminal.exit").read_text().strip() == str(result.returncode)
    report = json.loads((out / "throughput.json").read_text())
    assert report["scope"] == "performance_only_not_quality"
    for dtype in ("bf16", "int8"):
        item = report["models"][dtype]
        assert item["complete"] is (dtype != failed_dtype)
        assert item["exit_code"] == (2 if dtype == failed_dtype else 0)
        assert len(item["observations"]) == (0 if dtype == failed_dtype else 2)
