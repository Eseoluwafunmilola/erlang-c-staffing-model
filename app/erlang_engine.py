"""
Erlang C staffing engine.

Python version of the Excel model (Erlang_C_Staffing_Model.xlsx).
Every function here matches a column in the Interval_Data sheet,
so the results can be checked line by line against Excel.
"""

import math
import pandas as pd

# Default assumptions: same values as the Assumptions sheet in Excel
DEFAULTS = {
    "sl_target": 0.80,        # Service level target (80%)
    "answer_seconds": 20,     # Answer-time threshold (the "20" in 80/20)
    "interval_seconds": 1800, # 30-minute intervals
    "shrinkage": 0.30,        # Breaks, coaching, meetings, absence
    "cost_per_hour": 32.0,    # Loaded cost per agent hour ($)
    "buffer_agents": 2,       # A gap of 0 to +2 agents counts as "On target"
}


def _safe(x):
    """Round away tiny floating-point errors before ROUNDUP/ROUNDDOWN.

    Example: 21 / 0.7 should be exactly 30, but Python computes
    30.000000000000004, which would round UP to 31. Excel handles this
    correctly, so we round to 9 decimals first to match Excel.
    """
    return round(x, 9)


# ---------------------------------------------------------------------------
# Core Erlang C maths (one interval at a time)
# ---------------------------------------------------------------------------

def traffic_intensity(calls, aht, interval_seconds=1800):
    """Column H: workload in Erlangs = calls x AHT / interval length."""
    return calls * aht / interval_seconds


def erlang_c(agents, traffic):
    """Column K: probability a caller has to wait.

    Uses the Erlang B recursion, which is numerically stable and gives
    exactly the same result as Excel's POISSON.DIST formula.
    """
    if agents <= traffic:
        return 1.0  # Not enough agents: queue grows forever, everyone waits
    b = 1.0
    for n in range(1, agents + 1):
        b = traffic * b / (n + traffic * b)
    return agents * b / (agents - traffic * (1 - b))


def service_level(agents, traffic, aht, answer_seconds=20):
    """Column L: share of calls answered within the threshold."""
    if agents <= traffic:
        return 0.0
    pw = erlang_c(agents, traffic)
    return 1 - pw * math.exp(-(agents - traffic) * answer_seconds / aht)


def asa(agents, traffic, aht):
    """Column M: average speed of answer, in seconds."""
    if agents <= traffic:
        return None
    return erlang_c(agents, traffic) * aht / (agents - traffic)


def required_agents(calls, aht, sl_target=0.80, answer_seconds=20,
                    interval_seconds=1800):
    """Column O: smallest number of agents that meets the service target.

    Same idea as the Excel LET/SEQUENCE formula: start just above the
    traffic level and count up until the target is met.
    """
    traffic = traffic_intensity(calls, aht, interval_seconds)
    n = int(traffic) + 1
    while service_level(n, traffic, aht, answer_seconds) < sl_target:
        n += 1
    return n


# ---------------------------------------------------------------------------
# Full-week analysis (all intervals at once)
# ---------------------------------------------------------------------------

def analyse_intervals(df, a=None):
    """Add every Erlang C and impact column to the interval data.

    df needs: day, calls_offered, aht_sec, scheduled_agents
    Returns a new DataFrame with the same columns as Excel H to V.
    """
    a = {**DEFAULTS, **(a or {})}
    out = df.copy()
    keep = 1 - a["shrinkage"]
    half_hours = a["interval_seconds"] / 3600

    out["traffic"] = traffic_intensity(out["calls_offered"], out["aht_sec"],
                                       a["interval_seconds"])
    out["net_agents"] = [math.floor(_safe(s * keep))
                         for s in out["scheduled_agents"]]
    out["occupancy"] = out["traffic"] / out["net_agents"]
    out["prob_wait"] = [erlang_c(n, t)
                        for n, t in zip(out["net_agents"], out["traffic"])]
    out["service_level"] = [
        service_level(n, t, h, a["answer_seconds"])
        for n, t, h in zip(out["net_agents"], out["traffic"], out["aht_sec"])
    ]
    out["asa_sec"] = [asa(n, t, h) for n, t, h in
                      zip(out["net_agents"], out["traffic"], out["aht_sec"])]
    out["meets_target"] = out["service_level"] >= a["sl_target"]

    out["required_net"] = [
        required_agents(c, h, a["sl_target"], a["answer_seconds"],
                        a["interval_seconds"])
        for c, h in zip(out["calls_offered"], out["aht_sec"])
    ]
    out["required_scheduled"] = [math.ceil(_safe(r / keep))
                                 for r in out["required_net"]]
    out["gap"] = out["scheduled_agents"] - out["required_scheduled"]
    out["status"] = [
        "Understaffed" if g < 0
        else "Overstaffed" if g > a["buffer_agents"]
        else "On target"
        for g in out["gap"]
    ]

    out["calls_late"] = out["calls_offered"] * (1 - out["service_level"])
    out["surplus_hours"] = out["gap"].clip(lower=0) * half_hours
    out["shortfall_hours"] = (-out["gap"]).clip(lower=0) * half_hours
    out["surplus_cost"] = out["surplus_hours"] * a["cost_per_hour"]
    return out


def daily_summary(results):
    """Daily_Summary sheet: one row per day plus a Week Total row."""
    day_order = list(dict.fromkeys(results["day"]))  # keep Mon..Sat order
    g = results.groupby("day", sort=False).agg(
        calls_offered=("calls_offered", "sum"),
        calls_late=("calls_late", "sum"),
        surplus_hours=("surplus_hours", "sum"),
        shortfall_hours=("shortfall_hours", "sum"),
        surplus_cost=("surplus_cost", "sum"),
    ).reindex(day_order)
    g.loc["Week Total"] = g.sum()
    g["service_level"] = 1 - g["calls_late"] / g["calls_offered"]
    return g[["calls_offered", "calls_late", "service_level",
              "surplus_hours", "shortfall_hours", "surplus_cost"]]


def load_data(path):
    """Load the interval CSV (same data as the Excel Interval_Data sheet)."""
    return pd.read_csv(path)
