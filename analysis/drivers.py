"""Why a metric moved, as an accounting identity.

Rate effect uses period B weights, so the interaction sits inside the rate
effect. The two effects add up to the change. That is not a cause.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class SegmentInput:
    name: str
    numerator: float | None = None
    denominator: float | None = None
    value: float | None = None


@dataclass(frozen=True)
class SegmentEffect:
    name: str
    weight_a: float | None
    weight_b: float | None
    rate_a: float | None
    rate_b: float | None
    rate_effect: float | None
    mix_effect: float | None
    contribution: float
    small: bool


@dataclass(frozen=True)
class ChangeExplanation:
    metric: str
    dimension: str
    period_a: str
    period_b: str
    value_a: float
    value_b: float
    total_change: float
    rate_effect: float | None
    mix_effect: float | None
    segments: list[SegmentEffect]
    sentence: str


def explain_change(
    metric: str,
    dimension: str,
    period_a: str,
    period_b: str,
    kind: Literal["rate", "total"],
    rows_a: list[SegmentInput],
    rows_b: list[SegmentInput],
    *,
    min_denominator: float = 20,
) -> ChangeExplanation:
    if kind == "total":
        return _explain_total(metric, dimension, period_a, period_b, rows_a, rows_b)
    if kind == "rate":
        return _explain_rate(
            metric, dimension, period_a, period_b, rows_a, rows_b, min_denominator
        )
    raise ValueError("kind must be rate or total")


def _explain_total(metric, dimension, period_a, period_b, rows_a, rows_b) -> ChangeExplanation:
    values_a = _sum_values(rows_a)
    values_b = _sum_values(rows_b)
    value_a = sum(values_a.values())
    value_b = sum(values_b.values())
    segments = []
    for name in sorted(set(values_a) | set(values_b)):
        contribution = values_b.get(name, 0.0) - values_a.get(name, 0.0)
        segments.append(
            SegmentEffect(
                name=name,
                weight_a=None,
                weight_b=None,
                rate_a=None,
                rate_b=None,
                rate_effect=None,
                mix_effect=None,
                contribution=contribution,
                small=False,
            )
        )
    total_change = value_b - value_a
    return ChangeExplanation(
        metric=metric,
        dimension=dimension,
        period_a=period_a,
        period_b=period_b,
        value_a=value_a,
        value_b=value_b,
        total_change=total_change,
        rate_effect=None,
        mix_effect=None,
        segments=segments,
        sentence=_sentence(metric, period_a, period_b, value_a, value_b, total_change, segments),
    )


def _explain_rate(
    metric, dimension, period_a, period_b, rows_a, rows_b, min_denominator
) -> ChangeExplanation:
    bucket_a = _sum_rates(rows_a)
    bucket_b = _sum_rates(rows_b)
    num_a = sum(item[0] for item in bucket_a.values())
    den_a = sum(item[1] for item in bucket_a.values())
    num_b = sum(item[0] for item in bucket_b.values())
    den_b = sum(item[1] for item in bucket_b.values())
    value_a = 0.0 if den_a == 0 else num_a / den_a
    value_b = 0.0 if den_b == 0 else num_b / den_b
    segments: list[SegmentEffect] = []
    for name in sorted(set(bucket_a) | set(bucket_b)):
        left_num, left_den = bucket_a.get(name, (0.0, 0.0))
        right_num, right_den = bucket_b.get(name, (0.0, 0.0))
        if left_den == 0 and right_den == 0:
            continue
        weight_a = 0.0 if den_a == 0 else left_den / den_a
        weight_b = 0.0 if den_b == 0 else right_den / den_b
        if left_den > 0:
            rate_a = left_num / left_den
        elif den_a == 0:
            rate_a = 0.0
        else:
            rate_a = value_a
        rate_b = None if right_den == 0 else right_num / right_den
        rate_effect = 0.0 if right_den == 0 else weight_b * (rate_b - rate_a)
        mix_effect = (weight_b - weight_a) * rate_a
        segments.append(
            SegmentEffect(
                name=name,
                weight_a=weight_a,
                weight_b=weight_b,
                rate_a=rate_a,
                rate_b=rate_b,
                rate_effect=rate_effect,
                mix_effect=mix_effect,
                contribution=rate_effect + mix_effect,
                small=max(left_den, right_den) < min_denominator,
            )
        )
    rate_total = sum(item.rate_effect or 0.0 for item in segments)
    mix_total = sum(item.mix_effect or 0.0 for item in segments)
    return ChangeExplanation(
        metric=metric,
        dimension=dimension,
        period_a=period_a,
        period_b=period_b,
        value_a=value_a,
        value_b=value_b,
        total_change=value_b - value_a,
        rate_effect=rate_total,
        mix_effect=mix_total,
        segments=segments,
        sentence=_sentence(
            metric, period_a, period_b, value_a, value_b, value_b - value_a, segments
        ),
    )


def _sum_values(rows: list[SegmentInput]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for row in rows:
        totals[row.name] = totals.get(row.name, 0.0) + float(row.value or 0.0)
    return totals


def _sum_rates(rows: list[SegmentInput]) -> dict[str, tuple[float, float]]:
    totals: dict[str, list[float]] = {}
    for row in rows:
        bucket = totals.setdefault(row.name, [0.0, 0.0])
        bucket[0] += float(row.numerator or 0.0)
        bucket[1] += float(row.denominator or 0.0)
    return {name: (pair[0], pair[1]) for name, pair in totals.items()}


def _is_percent(metric: str) -> bool:
    return metric.endswith("_rate") or metric in {"csat", "nps"}


def _clean(value: float) -> float:
    return 0.0 if abs(value) < 1e-12 else value


def _fmt_number(value: float) -> str:
    value = _clean(value)
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.4g}"


def _fmt_level(metric: str, value: float) -> str:
    if _is_percent(metric):
        return f"{_clean(value) * 100:.2f}%"
    return _fmt_number(value)


def _fmt_change(metric: str, value: float) -> str:
    if _is_percent(metric):
        return f"{_clean(value) * 100:.2f} percentage points"
    return _fmt_number(value)


def _largest(segments: list[SegmentEffect]) -> SegmentEffect | None:
    if not segments:
        return None
    return max(segments, key=lambda item: (abs(item.contribution), item.name))


def _sentence(metric, period_a, period_b, value_a, value_b, total_change, segments) -> str:
    base = (
        f"{metric} moved from {_fmt_level(metric, value_a)} to {_fmt_level(metric, value_b)} "
        f"between {period_a} and {period_b}, a change of {_fmt_change(metric, total_change)}."
    )
    named = [item for item in segments if not item.small]
    small = [item for item in segments if item.small]
    focus = _largest(named)
    if focus is None:
        clause = (
            "Every segment is too small to single out; together they contributed "
            f"{_fmt_change(metric, total_change)}."
        )
        return f"{base} {clause}"
    if focus.rate_effect is None or focus.mix_effect is None:
        clause = f"{focus.name} contributed {_fmt_change(metric, focus.contribution)}."
    else:
        mix = focus.mix_effect
        rate = focus.rate_effect
        if abs(mix) > abs(rate) + 1e-12:
            which = "mix contributed more than rate"
        elif abs(rate) > abs(mix) + 1e-12:
            which = "rate contributed more than mix"
        else:
            which = "mix and rate contributed the same amount"
        clause = (
            f"{focus.name} contributed {_fmt_change(metric, focus.contribution)}, and {which}."
        )
    if small:
        other = sum(item.contribution for item in small)
        clause += f" Other small segments contributed {_fmt_change(metric, other)}."
    return f"{base} {clause}"
