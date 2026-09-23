"""B11 哨兵逐题评分与早停原因的回归。"""

from __future__ import annotations

from benchmark.independent_eval.b11_sentinel import assess_sentinel


def _validation(**overrides):
    value = {
        "target": 3600,
        "body_chars": 3600,
        "rel_error": 0.0,
        "truncated": False,
        "ngram_repeat": 0.1,
        "dup_para_ratio": 0.1,
        "failures": [],
    }
    value.update(overrides)
    return value


def _generation(**overrides):
    value = {
        "eos_token_found": True,
        "generation_limit_hit": False,
        "finish_reason": "stop",
    }
    value.update(overrides)
    return value


def test_sentinel_passes_clean_completed_output() -> None:
    result = assess_sentinel(
        validation=_validation(),
        generation=_generation(),
    )
    assert result["status"] == "PASS"
    assert result["anti_degeneration_status"] == "PASS"
    assert result["product_quality_status"] == "PASS"
    assert result["length_fit_30"] is True
    assert result["reasons"] == []


def test_sentinel_stops_on_all_registered_failure_classes() -> None:
    result = assess_sentinel(
        validation=_validation(
            target=1200,
            body_chars=839,
            ngram_repeat=0.30,
            dup_para_ratio=0.31,
            failures=["arc_parse_error:ValueError"],
        ),
        generation=_generation(
            eos_token_found=False,
            generation_limit_hit=True,
            finish_reason="length",
        ),
    )
    assert result["status"] == "FAIL"
    assert result["reasons"] == [
        "no_eos_or_generation_limit",
        "strict_format_failure",
        "ngram_repeat_threshold",
        "duplicate_paragraph_ratio_threshold",
        "short_body_below_minimum",
    ]


def test_short_body_guard_only_applies_to_short_target() -> None:
    result = assess_sentinel(
        validation=_validation(target=3600, body_chars=100, rel_error=0.9722),
        generation=_generation(),
    )
    assert result["status"] == "PASS"
    assert result["anti_degeneration_status"] == "PASS"
    assert result["product_quality_status"] == "FAIL"
    assert result["product_reasons"] == ["length_outside_30pct"]
    assert result["length_fit_30"] is False
    assert "short_body_below_minimum" not in result["reasons"]
