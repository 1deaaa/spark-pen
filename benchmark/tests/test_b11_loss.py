"""B11 加权 token loss 的无模型单元与梯度有限性测试。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
LOSS_PATH = ROOT / "sft-data-gen" / "b11_loss.py"
SPEC = importlib.util.spec_from_file_location("sparkpen_b11_loss", LOSS_PATH)
assert SPEC and SPEC.loader
B11 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(B11)

torch = pytest.importorskip("torch")


def _labels() -> "torch.Tensor":
    return torch.tensor([[-100, -100, 2, 3, 4, 9]], dtype=torch.long)


def test_uniform_loss_matches_unweighted_causal_mean() -> None:
    labels = _labels()
    logits = torch.zeros((1, labels.shape[1], 10), dtype=torch.float32, requires_grad=True)
    loss, stats = B11.weighted_causal_lm_loss(
        logits,
        labels,
        eos_token_id=9,
        scheme="uniform",
    )
    assert float(loss.detach()) == pytest.approx(torch.log(torch.tensor(10.0)).item(), rel=1e-6)
    assert stats["causal_valid_target_tokens"] == 4
    assert stats["scheme"] == "uniform"


def test_eos_weight_only_changes_eos_position_and_keeps_mask() -> None:
    weights, stats = B11.build_token_weights(
        _labels(),
        eos_token_id=9,
        scheme="eos",
        eos_weight=4.0,
    )
    assert weights.tolist() == [[0.0, 0.0, 1.0, 1.0, 1.0, 4.0]]
    assert stats["valid_target_tokens"] == 4
    assert stats["eos_tokens"] == 1
    assert stats["weight_sum"] == pytest.approx(7.0)


def test_eos_weight_survives_causal_shift_at_last_label_and_uniform_is_unchanged() -> None:
    labels = _labels()
    logits = torch.zeros((1, labels.shape[1], 10), dtype=torch.float32)

    uniform_loss, uniform_stats = B11.weighted_causal_lm_loss(
        logits,
        labels,
        eos_token_id=9,
        scheme="uniform",
    )
    eos_loss, eos_stats = B11.weighted_causal_lm_loss(
        logits,
        labels,
        eos_token_id=9,
        scheme="eos",
        eos_weight=16.0,
    )

    assert uniform_stats["causal_eos_tokens"] == 1
    assert uniform_stats["causal_eos_weight"] == pytest.approx(1.0)
    assert uniform_stats["causal_weight_sum"] == pytest.approx(4.0)
    assert eos_stats["causal_eos_tokens"] == 1
    assert eos_stats["causal_eos_weight"] == pytest.approx(16.0)
    assert eos_stats["causal_weight_sum"] == pytest.approx(19.0)
    assert float(uniform_loss) == pytest.approx(float(eos_loss))


def test_tail_weight_covers_last_target_tokens_including_eos() -> None:
    weights, stats = B11.build_token_weights(
        _labels(),
        eos_token_id=9,
        scheme="tail",
        tail_tokens=2,
        tail_weight=3.0,
    )
    assert weights.tolist() == [[0.0, 0.0, 1.0, 1.0, 3.0, 3.0]]
    assert stats["tail_tokens"] == 2
    assert stats["weight_sum"] == pytest.approx(8.0)


def test_weighted_loss_has_finite_nonzero_gradients() -> None:
    labels = _labels()
    logits = torch.randn((1, labels.shape[1], 10), dtype=torch.float32, requires_grad=True)
    loss, stats = B11.weighted_causal_lm_loss(
        logits,
        labels,
        eos_token_id=9,
        scheme="tail",
        tail_tokens=2,
        tail_weight=4.0,
    )
    loss.backward()
    assert stats["loss_finite"] is True
    assert logits.grad is not None
    assert bool(torch.isfinite(logits.grad).all())
    assert float(logits.grad.abs().sum()) > 0


def test_eos_scheme_rejects_missing_or_duplicate_eos() -> None:
    with pytest.raises(ValueError, match="恰有一个受监督 EOS"):
        B11.build_token_weights(
            torch.tensor([[-100, 2, 3]], dtype=torch.long),
            eos_token_id=9,
            scheme="eos",
            eos_weight=4.0,
        )
    with pytest.raises(ValueError, match="恰有一个受监督 EOS"):
        B11.build_token_weights(
            torch.tensor([[-100, 9, 3, 9]], dtype=torch.long),
            eos_token_id=9,
            scheme="eos",
            eos_weight=4.0,
        )
