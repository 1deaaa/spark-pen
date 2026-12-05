"""检查本轮独立LoRA产物；不把它按含MTP的完整checkpoint校验。"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'benchmark/independent_eval'))
from validate_gguf_finite import scan_float_tensors, sha256_file


def check(reader, source_keys):
    def field(name):
        value = reader.get_field(name)
        return value.contents() if value else None

    names = {tensor.name for tensor in reader.tensors}
    bases = {name.rsplit('.lora_', 1)[0] for name in names}
    layers = {int(match.group(1)) for name in names
              if (match := re.match(r'^blk\.(\d+)\.', name))}
    source_layers = {int(match.group(1)) for name in source_keys
                     if (match := re.search(r'\.layers\.(\d+)\.', name))}
    finite = scan_float_tensors(reader.tensors)
    checks = {
        'adapter_metadata': field('general.type') == 'adapter' and field('adapter.type') == 'lora',
        'architecture': field('general.architecture') == 'qwen35',
        'alpha': field('adapter.lora.alpha') == 16,
        'source_tensor_count': len(source_keys) == len(names) == len(reader.tensors) == 496,
        'source_layer_coverage': layers == source_layers == set(range(32)),
        'paired_projections': len(bases) * 2 == len(names) and all(
            {base + '.lora_a', base + '.lora_b'} <= names for base in bases),
        'fully_float_finite': finite['float_tensor_count'] == len(names) and finite['finite_status'] == 'PASS',
    }
    return {'status': 'PASS' if all(checks.values()) else 'FAIL', 'checks': checks,
            'artifact_kind': 'standalone_lora', 'finite': finite,
            'scope': '元数据、直接浮点有限性、源张量数量与层覆盖、A/B配对；不证明与true merge数值等价'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gguf-python-path', type=Path, required=True)
    parser.add_argument('--model', type=Path, default=ROOT / 'artifacts/route-exploration-20261018/b1-adapter-f32.gguf')
    parser.add_argument('--source', type=Path, default=ROOT / 'artifacts/measurement-review-20261003/m1-package/b1/adapter/adapter_model.safetensors')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.gguf_python_path))
    from gguf import GGUFReader
    from safetensors import safe_open

    model = args.model.resolve()
    source = args.source.resolve()
    with safe_open(source, framework='pt', device='cpu') as handle:
        keys = list(handle.keys())
    report = check(GGUFReader(model), keys)
    report.update(model_sha256=sha256_file(model), source_sha256=sha256_file(source))
    output = args.output or model.parent / 'b1-adapter-typed-check.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
