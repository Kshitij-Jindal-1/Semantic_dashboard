"""Mix and rate effects are an identity, including new and disappeared segments."""

import pytest

from analysis.drivers import SegmentInput, explain_change


def test_mix_only_identity_and_sentence():
    rows_a = [
        SegmentInput("X", numerator=10, denominator=50),
        SegmentInput("Y", numerator=20, denominator=50),
    ]
    rows_b = [
        SegmentInput("X", numerator=5, denominator=25),
        SegmentInput("Y", numerator=30, denominator=75),
    ]
    result = explain_change("sla_breach_rate", "priority", "2026-01", "2026-02", "rate", rows_a, rows_b)
    assert result.value_a == pytest.approx(0.30)
    assert result.value_b == pytest.approx(0.35)
    assert result.rate_effect == pytest.approx(0.0)
    assert result.mix_effect == pytest.approx(0.05)
    assert result.rate_effect + result.mix_effect == pytest.approx(result.total_change)
    assert result.sentence == (
        "sla_breach_rate moved from 30.00% to 35.00% between 2026-01 and 2026-02, "
        "a change of 5.00 percentage points. "
        "Y contributed 10.00 percentage points, and mix contributed more than rate."
    )
    assert "caused" not in result.sentence


def test_new_segment_uses_overall_period_a_rate():
    rows_a = [SegmentInput("X", numerator=20, denominator=100)]
    rows_b = [
        SegmentInput("X", numerator=10, denominator=50),
        SegmentInput("Z", numerator=30, denominator=50),
    ]
    result = explain_change("csat", "segment", "2026-06", "2026-09", "rate", rows_a, rows_b)
    fresh = next(item for item in result.segments if item.name == "Z")
    assert fresh.rate_a == pytest.approx(0.2)
    assert fresh.weight_a == pytest.approx(0.0)
    assert result.rate_effect == pytest.approx(0.2)
    assert result.mix_effect == pytest.approx(0.0)
    assert result.total_change == pytest.approx(0.2)
    assert result.rate_effect + result.mix_effect == pytest.approx(result.total_change)


def test_disappeared_segment_is_kept():
    rows_a = [
        SegmentInput("X", numerator=10, denominator=50),
        SegmentInput("Y", numerator=20, denominator=50),
    ]
    rows_b = [SegmentInput("X", numerator=20, denominator=100)]
    result = explain_change("nps", "segment", "2026-01", "2026-02", "rate", rows_a, rows_b)
    names = {item.name for item in result.segments}
    assert names == {"X", "Y"}
    assert result.rate_effect == pytest.approx(0.0)
    assert result.mix_effect == pytest.approx(-0.1)
    assert result.total_change == pytest.approx(-0.1)
    assert sum(item.contribution for item in result.segments) == pytest.approx(result.total_change)


def test_totals_use_value_deltas():
    rows_a = [SegmentInput("X", value=10), SegmentInput("Y", value=5)]
    rows_b = [SegmentInput("X", value=14)]
    result = explain_change("mrr", "plan", "2026-04", "2026-07", "total", rows_a, rows_b)
    by_name = {item.name: item.contribution for item in result.segments}
    assert by_name == {"X": 4, "Y": -5}
    assert result.total_change == pytest.approx(-1)
    assert result.rate_effect is None
    assert result.mix_effect is None
    assert result.sentence == (
        "mrr moved from 15 to 14 between 2026-04 and 2026-07, a change of -1. Y contributed -5."
    )
    assert "caused" not in result.sentence


def test_small_segments_stay_in_the_sum_and_leave_the_sentence():
    rows_a = [
        SegmentInput("big", numerator=50, denominator=100),
        SegmentInput("tiny", numerator=1, denominator=2),
    ]
    rows_b = [
        SegmentInput("big", numerator=50, denominator=100),
        SegmentInput("tiny", numerator=1, denominator=2),
    ]
    result = explain_change("sla_breach_rate", "segment", "2026-01", "2026-02", "rate", rows_a, rows_b)
    assert sum(item.contribution for item in result.segments) == pytest.approx(result.total_change)
    assert any(item.name == "tiny" and item.small for item in result.segments)
    assert "tiny" not in result.sentence
    assert "other" in result.sentence.lower() or "Other" in result.sentence
    assert "contributed" in result.sentence


def test_hand_worked_rate_case_adds_up():
    # Period A: X 10/40 and Y 10/60, overall 20/100 = 0.2
    # Period B: X 20/50 and Y 5/50, overall 25/100 = 0.25
    # Change is 0.05. Rate and mix effects must add to that change.
    rows_a = [
        SegmentInput("X", numerator=10, denominator=40),
        SegmentInput("Y", numerator=10, denominator=60),
    ]
    rows_b = [
        SegmentInput("X", numerator=20, denominator=50),
        SegmentInput("Y", numerator=5, denominator=50),
    ]
    result = explain_change("churn_rate", "segment", "2026-03", "2026-04", "rate", rows_a, rows_b)
    assert result.total_change == pytest.approx(0.05)
    assert result.rate_effect + result.mix_effect == pytest.approx(result.total_change)
    assert "contributed" in result.sentence
    assert "caused" not in result.sentence
