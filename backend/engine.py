"""Deterministic budget allocation and evidence-first metrics.

The planner uses a documented diminishing-returns HEURISTIC, not a claim
of globally optimal business outcomes. Currency is always integer cents.
"""
from __future__ import annotations
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Any
import math

CHANNELS: dict[str, dict[str, Any]] = {
    "search": {"name": "Paid Search", "cpm": 14.8, "ctr": 0.037, "cvr": 0.064, "quality": 1.42, "saturation": 0.26, "color": "#5A8FF4", "source": "DEMO reference: hypothetical search benchmarks"},
    "social": {"name": "Paid Social", "cpm": 9.5, "ctr": 0.018, "cvr": 0.038, "quality": 1.14, "saturation": 0.31, "color": "#9B81F4", "source": "DEMO reference: hypothetical social benchmarks"},
    "ctv": {"name": "Connected TV", "cpm": 25, "ctr": 0.0028, "cvr": 0.012, "quality": 1.00, "saturation": 0.35, "color": "#42B9B4", "source": "DEMO reference: hypothetical video benchmarks"},
    "display": {"name": "Display", "cpm": 6.3, "ctr": 0.006, "cvr": 0.016, "quality": 0.78, "saturation": 0.40, "color": "#EAAA5A", "source": "DEMO reference: hypothetical display benchmarks"},
    "audio": {"name": "Digital Audio", "cpm": 17.2, "ctr": 0.0035, "cvr": 0.014, "quality": 0.86, "saturation": 0.36, "color": "#F17D9F", "source": "DEMO reference: hypothetical audio benchmarks"},
}

# Explicitly HYPOTHETICAL objective weights. With real planning references,
# replace them with measured cost/response curves per market and audience.
OBJECTIVE_WEIGHTS={
    'conversions': {'search':1.40,'social':1.12,'ctv':.92,'display':.82,'audio':.75},
    'reach': {'search':.66,'social':1.08,'ctv':1.42,'display':1.18,'audio':1.28},
    'traffic': {'search':1.30,'social':1.25,'ctv':.50,'display':1.24,'audio':.58},
}

class PlanningError(ValueError):
    pass


def cents(value: int | float | str | Decimal) -> int:
    try:
        d=Decimal(str(value))
        if not d.is_finite():raise ValueError('Money amount must be finite')
        return int((d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, OverflowError) as ex:
        raise ValueError('Invalid decimal money amount') from ex


def money(c: int) -> float:
    return round(c / 100, 2)


def _caps(c: dict, total: int) -> tuple[int, int]:
    # User-facing percentages are integer 0..100. Enforce integer cents.
    lo = int(Decimal(total * int(c["min_pct"])) / Decimal(100))
    hi = int(Decimal(total * int(c["max_pct"])) / Decimal(100))
    return lo, hi


def check_constraints(budget_cents: int, constraints: list[dict]) -> dict:
    if budget_cents <= 0 or budget_cents > 5_000_000_000:
        raise PlanningError("Budget must be between $0.01 and $50,000,000.00")
    if not constraints:
        raise PlanningError("At least one channel is required")
    ids: set[str] = set()
    min_sum, max_sum = 0, 0
    for c in constraints:
        key = c["channel"]
        if key in ids:
            raise PlanningError(f"Duplicate channel: {key}")
        ids.add(key)
        if key not in CHANNELS:
            raise PlanningError(f"Unsupported channel: {key}")
        lo, hi = int(c["min_pct"]), int(c["max_pct"])
        if not c.get("eligible", True) and (lo != 0 or hi != 0):
            raise PlanningError(f"Excluded channel {key} must have 0% min and max")
        if lo < 0 or hi > 100 or lo > hi:
            raise PlanningError(f"Invalid percentage range for {key}: {lo}–{hi}")
        if c.get("eligible", True):
            min_sum += lo
            max_sum += hi
    if min_sum > 100:
        raise PlanningError(f"Infeasible constraints: channel minimums total {min_sum}% (must not exceed 100%). Reduce one or more minimums.")
    if max_sum < 100:
        raise PlanningError(f"Infeasible constraints: channel maximums total {max_sum}% (must be at least 100%). Raise one or more maximums.")
    # Can exact integer-cent maximums cover the whole? Percent floors may cause a few cents deficiency.
    upper_total = sum(_caps(c, budget_cents)[1] for c in constraints if c.get("eligible", True))
    if upper_total < budget_cents:
        raise PlanningError("Infeasible at cent precision: channel caps do not sum to the budget; raise a maximum by at least 1 percentage point")
    return {"min_total_pct": min_sum, "max_total_pct": max_sum}


def allocate(budget_cents: int, constraints: list[dict], quality_adjust: dict[str, float] | None = None, locked: dict[str, int] | None = None, objective: str = 'conversions') -> dict:
    """Feasible allocation with decreasing returns, deterministic ties & cent-accuracy.

    locked amounts are already-spent dollars and can't be reduced. max/min
    constraints apply to FINAL lifetime campaign allocations.
    """
    check_constraints(budget_cents, constraints)
    if objective not in OBJECTIVE_WEIGHTS:
        raise PlanningError(f"Unsupported optimization objective: {objective}")
    locked = locked or {}
    qualities = quality_adjust or {}
    result: dict[str, int] = {}
    bounds: dict[str, tuple[int, int]] = {}
    for c in constraints:
        k = c["channel"]
        low, high = _caps(c, budget_cents) if c.get("eligible", True) else (0, 0)
        taken = int(locked.get(k, 0))
        if taken < 0:
            raise PlanningError(f"Negative committed/spent amount for {k}")
        if taken > high:
            raise PlanningError(f"Already spent on {k} ({money(taken):,.2f}) exceeds its max cap ({money(high):,.2f}); human must resolve the conflict")
        bounds[k] = low, high
        result[k] = max(low, taken)
    remainder = budget_cents - sum(result.values())
    if remainder < 0:
        raise PlanningError("Existing spend and mandatory minimums exceed campaign budget")
    if sum(bounds[k][1] - result[k] for k in result) < remainder:
        raise PlanningError("Remaining channel capacity cannot cover unspent budget")
    # At most 500 greedy decisions; each step assigns a bounded tranche.
    # Final tranche is exact cents; margins recalculated after each award.
    steps = 500
    tranche = max(1, math.ceil(budget_cents / steps))
    while remainder:
        eligible = [k for k in result if result[k] < bounds[k][1]]
        if not eligible:
            raise PlanningError("Budget could not be fully allocated")
        def score(k: str) -> float:
            base = CHANNELS[k]
            q = max(0.05, min(3.0, float(qualities.get(k, 1.0))))
            return float(base["quality"]) * OBJECTIVE_WEIGHTS[objective][k] * q / (1 + result[k] / max(1, budget_cents * float(base["saturation"])))
        winner = sorted(eligible, key=lambda k: (-score(k), k))[0]
        award = min(remainder, tranche, bounds[winner][1] - result[winner])
        result[winner] += award
        remainder -= award
    assert sum(result.values()) == budget_cents
    for k, val in result.items():
        assert bounds[k][0] <= val <= bounds[k][1]
        assert val >= locked.get(k, 0)
    return {"amounts": result, "method": f"Deterministic diminishing-returns heuristic optimized for hypothetical {objective} weights; not a proof of globally optimal business outcomes", "bounds": {k: {"min_cents": v[0], "max_cents": v[1]} for k,v in bounds.items()}}



def equal_allocation_baseline(budget_cents: int, constraints: list[dict]) -> dict[str,int]:
    """Constraints-feasible fair-share comparator. No external performance claims."""
    check_constraints(budget_cents,constraints)
    amounts={}
    caps={}
    for c in constraints:
        low,high=_caps(c,budget_cents) if c.get('eligible',True) else (0,0)
        amounts[c['channel']]=low
        caps[c['channel']]=high
    remaining=budget_cents-sum(amounts.values())
    if remaining<0:raise PlanningError('Minimum allocations exceed total budget')
    while remaining:
        candidates=[k for k in sorted(amounts) if amounts[k]<caps[k]]
        if not candidates:raise PlanningError('Cannot fit fair-share baseline within caps')
        part=max(1,remaining//len(candidates))
        used=0
        for k in candidates:
            award=min(remaining-used,part,caps[k]-amounts[k])
            amounts[k]+=award
            used+=award
        remaining-=used
    assert sum(amounts.values())==budget_cents
    return amounts


def estimate(amounts: dict[str, int], objective: str) -> dict:
    """All output is explicitly PROJECTED with hypothetical DEMO assumptions."""
    out: dict = {}
    for k, spend in amounts.items():
        reference = CHANNELS[k]
        dollars = spend / 100
        imp = round(dollars / reference["cpm"] * 1000) if reference["cpm"] else 0
        clicks = round(imp * reference["ctr"])
        conversions = round(clicks * reference["cvr"])
        out[k] = {
            "spend_cents": spend, "share_pct": None, "impressions": imp,
            "clicks": clicks, "conversions": conversions,
            "cpm": reference["cpm"], "ctr": reference["ctr"], "cvr": reference["cvr"],
            "range_low": round(conversions * .75), "range_high": round(conversions * 1.25),
            "label": "PROJECTED · DEMO assumptions", "source": reference["source"],
        }
    total = sum(amounts.values())
    for v in out.values():
        v["share_pct"] = round(v["spend_cents"] / total * 100, 2) if total else 0
    return {"channels": out, "total": {"spend_cents": total,
            "impressions": sum(v["impressions"] for v in out.values()),
            "clicks": sum(v["clicks"] for v in out.values()),
            "conversions": sum(v["conversions"] for v in out.values())},
        "label": "PROJECTED · illustrative, not a guarantee",
        "assumptions": "Hypothetical CPM, click-through and conversion rates; simple uncertainty band ±25% is a scenario sensitivity range, NOT a statistically estimated confidence interval. Attribution and overlap are not modeled.",
        "objective": objective}


def safe_div(n: float, d: float, multiplier: float = 1) -> float | None:
    return round(n / d * multiplier, 5) if d else None


def performance_review(campaign: dict) -> dict:
    rows = campaign.get("performance", [])
    channel_ids = [c["channel"] for c in campaign["constraints"]]
    agg = {k: {"spend_cents": 0, "impressions": 0, "clicks": 0, "conversions": 0, "revenue_cents": 0, "records": 0} for k in channel_ids}
    dates = []
    for row in rows:
        k = row["channel"]
        if k not in agg:
            continue
        v = agg[k]
        for metric in ["spend_cents", "impressions", "clicks", "conversions", "revenue_cents"]:
            v[metric] += int(row.get(metric, 0))
        v["records"] += 1
        dates.append(row["date"])
    as_of = max(dates) if dates else None
    try:
        start = date.fromisoformat(campaign["start_date"])
        end = date.fromisoformat(campaign["end_date"])
        through = date.fromisoformat(as_of) if as_of else start
        days = max(1, (end - start).days + 1)
        elapsed = max(0, min(days, (through - start).days + 1))
        pace = elapsed / days
    except (ValueError, TypeError):
        pace = None
    total_spent = sum(v["spend_cents"] for v in agg.values())
    plan = campaign.get("plan") or {"amounts": {}}
    deltas = []
    for k, v in agg.items():
        v["cpm"] = safe_div(v["spend_cents"] / 100 * 1000, v["impressions"])
        v["ctr"] = safe_div(v["clicks"], v["impressions"], 100)
        v["cpa"] = safe_div(v["spend_cents"] / 100, v["conversions"])
        v["roas"] = safe_div(v["revenue_cents"], v["spend_cents"])
        expected = round(plan.get("amounts", {}).get(k, 0) * pace) if pace is not None else None
        v["expected_spend_cents"] = expected
        v["delta_cents"] = v["spend_cents"] - expected if expected is not None else None
        if expected is not None and expected:
            v["delta_pct"] = round(100 * (v["spend_cents"] - expected) / expected, 1)
        else:
            v["delta_pct"] = None
        if expected is not None and abs(v["spend_cents"] - expected) >= max(20000, round(campaign["budget_cents"] * .012)):
            deltas.append({"channel": k, "delta_cents": v["delta_cents"], "delta_pct": v["delta_pct"],
                           "kind": "overpacing" if v["delta_cents"] > 0 else "underpacing",
                           "evidence": f"{'SYNTHETIC REPLAY' if campaign.get('performance_source',{}).get('demo') else 'Recorded'} spend {money(v['spend_cents']):,.2f} vs linear expected {money(expected):,.2f} from {v['records']} rows through {as_of}"})
    deltas.sort(key=lambda d: abs(d["delta_cents"]), reverse=True)
    daily: dict[str, dict] = {}
    for r in rows:
        d = daily.setdefault(r["date"], {"date": r["date"], "spend_cents": 0, "conversions": 0, "impressions": 0})
        d["spend_cents"] += r["spend_cents"]
        d["conversions"] += r["conversions"]
        d["impressions"] += r["impressions"]
    return {"channels": agg, "total_spent_cents": total_spent,
            "remaining_cents": campaign["budget_cents"] - total_spent,
            "pace_pct": round(pace * 100, 2) if pace is not None else None,
            "as_of": as_of, "daily": sorted(daily.values(), key=lambda x: x["date"]),
            "anomalies": deltas, "type": "SYNTHETIC REPLAY (not measured) with linear-pacing baseline" if campaign.get("performance_source",{}).get("demo") else "RECORDED OBSERVATIONS with linear-pacing baseline",
            "limitations": "Pacing deltas are descriptive, not proof of cause. Linear expected pacing ignores booked flights, commitments, seasonality and non-linear delivery. Revenue and conversions require consistent attribution."}


def make_optimization(campaign: dict) -> dict:
    if not campaign.get("plan"):
        raise PlanningError("Generate a media plan before optimizing")
    review = performance_review(campaign)
    if not campaign.get("performance"):
        raise PlanningError("Import measured or DEMO-LABELLED performance before optimizing")
    if review["remaining_cents"] < 0:
        raise PlanningError("Actual spend exceeds total campaign budget; manual intervention required")
    spent = {k: v["spend_cents"] for k, v in review["channels"].items()}
    # Don't call observed CPA reliable on tiny samples: shrink multiplier toward 1.
    qualities: dict[str, float] = {}
    evidence: dict[str, str] = {}
    for k,v in review["channels"].items():
        if v["conversions"] >= 10 and v["spend_cents"] >= 10000:
            projected = campaign.get("plan", {}).get("projection", {}).get("channels", {}).get(k, {})
            baseline_cpa = safe_div(projected.get("spend_cents",0) / 100, projected.get("conversions",0))
            observed_cpa = v["cpa"]
            if observed_cpa and baseline_cpa:
                factor = max(.65, min(1.35, baseline_cpa / observed_cpa))
                qualities[k] = .5 + .5 * factor
                evidence[k] = f"{'SYNTHETIC REPLAY' if campaign.get('performance_source',{}).get('demo') else 'RECORDED'}: {v['conversions']} conversions on {money(v['spend_cents']):,.2f} spend; calculated CPA {observed_cpa:.2f}; illustrative reference CPA {baseline_cpa:.2f}. Conservative 50% shrinkage used."
            else:
                qualities[k] = 1
                evidence[k] = "Insufficient comparable CPA evidence; no quality adjustment applied"
        else:
            qualities[k] = 1
            evidence[k] = "Insufficient observations for CPA comparison; model uses prior assumption"
    result = allocate(campaign["budget_cents"], campaign["constraints"], qualities, spent, objective=campaign["objective"])
    before = campaign["plan"]["amounts"]
    shifts = {k: result["amounts"][k] - before.get(k,0) for k in result["amounts"]}
    return {"baseline_amounts": before, "proposed_amounts": result["amounts"],
            "shifts_cents": shifts, "locked_spent_cents": spent,
            "evidence": evidence, "observed": review, "projection": estimate(result["amounts"], campaign["objective"]),
            "status": "pending_review", "reason": "Reallocate ONLY remaining budget using a bounded efficiency adjustment; approval affects a simulated plan, never a live ad platform.",
            "limitations": "Illustrative optimization based on synthetic or supplied measures; without randomized tests it cannot establish incremental lift. Does not alter already-spent funds or booked inventory.",
            "method": result["method"]}
