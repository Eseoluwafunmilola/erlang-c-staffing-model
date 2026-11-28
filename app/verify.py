"""
Check the Python engine against the Excel model.

Run from the app folder:   python verify.py
Every line should say MATCH.
"""

from pathlib import Path
from erlang_engine import load_data, analyse_intervals, daily_summary

DATA = Path(__file__).resolve().parent.parent / "data" / "interval_data.csv"

df = load_data(DATA)
res = analyse_intervals(df)
week = daily_summary(res)

# Numbers taken from the finished Excel model
checks = [
    ("Mon 08:00 service level",   res.loc[0, "service_level"],     0.8894, 4),
    ("Mon 09:30 service level",   res.loc[3, "service_level"],     0.4070, 4),
    ("Mon 09:30 required net",    res.loc[3, "required_net"],      41,     0),
    ("Mon 09:30 staffing gap",    res.loc[3, "gap"],               -5,     0),
    ("Monday service level",      week.loc["Monday", "service_level"], 0.760, 3),
    ("Week service level",        week.loc["Week Total", "service_level"], 0.841, 3),
    ("Week surplus hours",        week.loc["Week Total", "surplus_hours"], 102.0, 1),
    ("Week shortfall hours",      week.loc["Week Total", "shortfall_hours"], 22.0, 1),
    ("Week surplus cost ($)",     week.loc["Week Total", "surplus_cost"], 3264, 0),
    ("Intervals below target",    int((~res["meets_target"]).sum()), 17, 0),
]

print(f"{'Check':<28}{'Python':>12}{'Excel':>12}   Result")
print("-" * 60)
all_ok = True
for name, py, xl, dp in checks:
    ok = round(float(py), dp) == round(float(xl), dp)
    all_ok &= ok
    print(f"{name:<28}{round(float(py), dp):>12}{xl:>12}   "
          f"{'MATCH' if ok else 'DIFFERENT'}")

print("-" * 60)
print("All checks match Excel." if all_ok else "Some checks differ. See above.")
print()
print(week.round(3).to_string())
