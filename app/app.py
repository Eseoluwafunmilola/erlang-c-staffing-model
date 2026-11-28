"""
Northside Contact Centre: Erlang C Staffing App

Interactive version of the Excel model. Move the sliders on the left to
test "what if" scenarios, and every number and chart updates instantly.

Run from the app folder:   streamlit run app.py
"""

import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from ai_assistant import ask_ai, build_context
from erlang_engine import DEFAULTS, analyse_intervals, daily_summary, load_data

DATA = Path(__file__).resolve().parent.parent / "data" / "interval_data.csv"

st.set_page_config(page_title="Erlang C Staffing Model", layout="wide")


# ---------------------------------------------------------------------------
# Data and calculations (cached so the app stays fast)
# ---------------------------------------------------------------------------

@st.cache_data
def get_raw():
    df = load_data(DATA)
    df["label"] = df["day"].str[:3] + " " + df["interval_start"]
    return df


@st.cache_data
def run_model(volume_pct, aht_pct, sl_target, shrinkage, cost_per_hour):
    """Apply the scenario to the raw data, then run the Erlang C engine."""
    df = get_raw().copy()
    df["calls_offered"] = df["calls_offered"] * (1 + volume_pct / 100)
    df["aht_sec"] = df["aht_sec"] * (1 + aht_pct / 100)
    assumptions = {
        "sl_target": sl_target,
        "shrinkage": shrinkage,
        "cost_per_hour": cost_per_hour,
    }
    res = analyse_intervals(df, assumptions)
    return res, daily_summary(res)


# ---------------------------------------------------------------------------
# Sidebar: scenario controls
# ---------------------------------------------------------------------------

st.sidebar.header("Scenario controls")
st.sidebar.caption("The schedule stays fixed. Change demand or targets to "
                   "see how well the current schedule copes.")

volume_pct = st.sidebar.slider("Call volume change (%)", -30, 30, 0, step=5)
aht_pct = st.sidebar.slider("Handle time (AHT) change (%)", -20, 20, 0, step=5)
sl_target = st.sidebar.slider("Service level target (%)", 60, 95,
                              int(DEFAULTS["sl_target"] * 100), step=5) / 100
shrinkage = st.sidebar.slider("Shrinkage (%)", 15, 45,
                              int(DEFAULTS["shrinkage"] * 100), step=5) / 100
cost_per_hour = st.sidebar.number_input("Loaded cost per agent hour ($)",
                                        min_value=15.0, max_value=80.0,
                                        value=DEFAULTS["cost_per_hour"],
                                        step=1.0)

days = list(dict.fromkeys(get_raw()["day"]))
day_choice = st.sidebar.selectbox("Show intervals for", ["All days"] + days)

st.sidebar.divider()
st.sidebar.caption(f"Answer-time threshold: {DEFAULTS['answer_seconds']} sec  \n"
                   "Interval length: 30 min  \n"
                   "Data: simulated week, 11–16 Jan 2027")


# ---------------------------------------------------------------------------
# Run the model: scenario and baseline (for comparison)
# ---------------------------------------------------------------------------

res, week = run_model(volume_pct, aht_pct, sl_target, shrinkage, cost_per_hour)
base_res, base_week = run_model(0, 0, DEFAULTS["sl_target"],
                                DEFAULTS["shrinkage"], DEFAULTS["cost_per_hour"])

is_baseline = (volume_pct == 0 and aht_pct == 0
               and sl_target == DEFAULTS["sl_target"]
               and shrinkage == DEFAULTS["shrinkage"]
               and cost_per_hour == DEFAULTS["cost_per_hour"])

tot = week.loc["Week Total"]
base_tot = base_week.loc["Week Total"]
below = int((~res["meets_target"]).sum())
base_below = int((~base_res["meets_target"]).sum())


def delta(now, before, fmt):
    """Show a change vs baseline only when a scenario is active."""
    if is_baseline:
        return None
    diff = now - before
    return fmt.format(diff) if abs(diff) > 1e-9 else "no change"


# ---------------------------------------------------------------------------
# Header and KPI tiles
# ---------------------------------------------------------------------------

st.title("Northside Contact Centre: Weekly Staffing Performance")
st.caption("Erlang C analysis | Simulated data | Week of 11 Jan 2027")
if not is_baseline:
    st.info("Scenario active. Small grey numbers under each KPI show the "
            "change versus the original week.")

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Week service level", f"{tot['service_level']:.1%}",
          delta(tot["service_level"] * 100, base_tot["service_level"] * 100,
                "{:+.1f} pts"))
k2.metric("Intervals below target", f"{below} of {len(res)}",
          delta(below, base_below, "{:+d}"), delta_color="inverse")
k3.metric("Shortfall hours", f"{tot['shortfall_hours']:.1f}",
          delta(tot["shortfall_hours"], base_tot["shortfall_hours"], "{:+.1f}"),
          delta_color="inverse")
k4.metric("Surplus hours", f"{tot['surplus_hours']:.1f}",
          delta(tot["surplus_hours"], base_tot["surplus_hours"], "{:+.1f}"),
          delta_color="inverse")
k5.metric("Weekly surplus cost", f"${tot['surplus_cost']:,.0f}",
          delta(tot["surplus_cost"], base_tot["surplus_cost"], "{:+,.0f}"),
          delta_color="inverse")

st.divider()


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------

c1, c2 = st.columns([2, 3])

# Chart 1: service level by day vs target
with c1:
    st.subheader("Service level by day")
    by_day = week.drop("Week Total").reset_index()
    by_day["below"] = by_day["service_level"] < sl_target

    bars = alt.Chart(by_day).mark_bar().encode(
        x=alt.X("day:N", sort=days, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("service_level:Q", title="Service level",
                axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
        color=alt.condition("datum.below", alt.value("#C0392B"),
                            alt.value("#2E5C9A")),
        tooltip=[alt.Tooltip("day:N", title="Day"),
                 alt.Tooltip("service_level:Q", title="Service level",
                             format=".1%"),
                 alt.Tooltip("shortfall_hours:Q", title="Shortfall hrs"),
                 alt.Tooltip("surplus_hours:Q", title="Surplus hrs")],
    )
    target_line = alt.Chart(pd.DataFrame({"target": [sl_target]})).mark_rule(
        color="#555555", strokeDash=[6, 4], size=2
    ).encode(y="target:Q")
    st.altair_chart((bars + target_line).properties(height=340),
                    width="stretch")
    st.caption(f"Red bars are below the {sl_target:.0%} target "
               "(dashed line).")

# Chart 2: scheduled vs required agents by interval
with c2:
    st.subheader("Scheduled vs required agents")
    view = res if day_choice == "All days" else res[res["day"] == day_choice]
    view = view.reset_index(drop=True)
    long = view.melt(
        id_vars=["label", "status", "gap"],
        value_vars=["scheduled_agents", "required_scheduled"],
        var_name="series", value_name="agents",
    )
    long["series"] = long["series"].map({
        "scheduled_agents": "Scheduled",
        "required_scheduled": "Required",
    })
    labels = list(view["label"])
    step = 6 if day_choice == "All days" else 2
    lines = alt.Chart(long).mark_line().encode(
        x=alt.X("label:N", sort=labels, title=None,
                axis=alt.Axis(values=labels[::step], labelAngle=-90)),
        y=alt.Y("agents:Q", title="Agents (before shrinkage)"),
        color=alt.Color("series:N", title=None,
                        scale=alt.Scale(domain=["Scheduled", "Required"],
                                        range=["#2E5C9A", "#C0392B"]),
                        legend=alt.Legend(orient="top")),
        strokeDash=alt.StrokeDash("series:N", legend=None,
                                  scale=alt.Scale(domain=["Scheduled", "Required"],
                                                  range=[[1, 0], [6, 4]])),
        tooltip=[alt.Tooltip("label:N", title="Interval"),
                 alt.Tooltip("series:N", title="Line"),
                 alt.Tooltip("agents:Q", title="Agents"),
                 alt.Tooltip("gap:Q", title="Gap"),
                 alt.Tooltip("status:N", title="Status")],
    )
    st.altair_chart(lines.properties(height=340), width="stretch")
    st.caption("Where the dashed red line rises above the blue line, the "
               "interval is understaffed.")

st.divider()


# ---------------------------------------------------------------------------
# Key findings (calculated from the current scenario)
# ---------------------------------------------------------------------------

st.subheader("Key findings")

worst = res.loc[res["service_level"].idxmin()]
by_day_only = week.drop("Week Total")
worst_day = by_day_only["service_level"].idxmin()
most_surplus_day = by_day_only["surplus_hours"].idxmax()
short = tot["shortfall_hours"]
surplus = tot["surplus_hours"]

findings = [
    f"The centre answers **{tot['service_level']:.1%}** of calls within "
    f"{DEFAULTS['answer_seconds']} seconds this week, against the "
    f"**{sl_target:.0%}** target.",
    f"**{below} of {len(res)}** intervals miss the target. The weakest day "
    f"is **{worst_day}** at **{by_day_only.loc[worst_day, 'service_level']:.1%}**, "
    f"and the worst single interval is **{worst['label']}** at "
    f"**{worst['service_level']:.0%}**.",
    f"The schedule has **{surplus:.1f} surplus hours** "
    f"(**${tot['surplus_cost']:,.0f}**/week, mostly on **{most_surplus_day}**) "
    f"and **{short:.1f} shortfall hours**.",
]
if short > 0 and surplus >= short:
    findings.append(
        f"Shortfall equals **{short / surplus:.0%} of the surplus**, so the gap "
        "can be closed by moving existing hours rather than hiring."
    )
elif short > surplus:
    findings.append(
        "Shortfall is **larger than the surplus**. Moving hours alone won't fix "
        "this scenario, so extra capacity would be needed."
    )
elif short == 0 and surplus > 0:
    findings.append(
        "No interval is short of staff, so up to **"
        f"{surplus:.1f} hours** could be released or redeployed "
        "(for example to training, back-office work or shorter shifts)."
    )
for f in findings:
    st.markdown(f"- {f}")

st.divider()


# ---------------------------------------------------------------------------
# AI analyst (OpenAI)
# ---------------------------------------------------------------------------

def get_secret(name):
    """Read a setting from .streamlit/secrets.toml or an environment variable."""
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass  # no secrets file: that's fine
    return os.environ.get(name)


st.subheader("AI analyst")
st.caption("Uses OpenAI to explain the current scenario in plain English. "
           "All numbers come from the Erlang C model above; the AI only "
           "interprets them.")

api_key = get_secret("OPENAI_API_KEY")
if not api_key:
    api_key = st.text_input("OpenAI API key", type="password",
                            help="Or save it in .streamlit/secrets.toml as "
                                 "OPENAI_API_KEY so you don't have to paste "
                                 "it each time.")
model = get_secret("OPENAI_MODEL") or "gpt-4o-mini"

settings = {
    "volume_pct": volume_pct, "aht_pct": aht_pct, "sl_target": sl_target,
    "shrinkage": shrinkage, "cost_per_hour": cost_per_hour,
    "answer_seconds": DEFAULTS["answer_seconds"],
}
context = build_context(res, week, settings)
scenario_key = (volume_pct, aht_pct, sl_target, shrinkage, cost_per_hour)

if "ai_answers" not in st.session_state:
    st.session_state.ai_answers = {}

col_a, col_b = st.columns([1, 2])
with col_a:
    explain = st.button("Explain this scenario", type="primary",
                        disabled=not api_key)
with col_b:
    question = st.text_input("Or ask a question about this scenario",
                             placeholder="e.g. Which day should we move "
                                         "hours from first?")
    ask = st.button("Ask", disabled=not (api_key and question))

if explain or ask:
    with st.spinner("Analysing the scenario..."):
        try:
            answer = ask_ai(api_key, model, context,
                            question if ask else None)
            st.session_state.ai_answers[scenario_key] = answer
        except Exception as e:
            st.error(f"The AI request didn't work: {e}")

if scenario_key in st.session_state.ai_answers:
    st.markdown(st.session_state.ai_answers[scenario_key])
elif api_key:
    st.caption("Click **Explain this scenario** for an AI briefing. Move a "
               "slider and click again to compare scenarios.")

with st.expander("See exactly what the AI receives"):
    st.code(context, language=None)

st.divider()


# ---------------------------------------------------------------------------
# Detail tables
# ---------------------------------------------------------------------------

tab1, tab2 = st.tabs(["Daily summary", "Interval detail"])

with tab1:
    show = week.reset_index().rename(columns={
        "day": "Day", "calls_offered": "Calls", "calls_late": "Calls late",
        "service_level": "Service level", "surplus_hours": "Surplus hrs",
        "shortfall_hours": "Shortfall hrs", "surplus_cost": "Surplus cost ($)",
    })
    st.dataframe(
        show.style.format({
            "Calls": "{:,.0f}", "Calls late": "{:,.0f}",
            "Service level": "{:.1%}", "Surplus hrs": "{:.1f}",
            "Shortfall hrs": "{:.1f}", "Surplus cost ($)": "${:,.0f}",
        }),
        hide_index=True, width="stretch",
    )

with tab2:
    detail = view[["label", "calls_offered", "aht_sec", "scheduled_agents",
                   "net_agents", "service_level", "required_scheduled", "gap",
                   "status"]].rename(columns={
        "label": "Interval", "calls_offered": "Calls", "aht_sec": "AHT (sec)",
        "scheduled_agents": "Scheduled", "net_agents": "Net agents",
        "service_level": "Service level", "required_scheduled": "Required",
        "gap": "Gap", "status": "Status",
    })

    def colour_status(val):
        return {
            "Understaffed": "background-color: #F5C6C2",
            "Overstaffed": "background-color: #FCEBB6",
            "On target": "background-color: #D5EDD9",
        }.get(val, "")

    styled = detail.style.format({
        "Calls": "{:,.0f}", "AHT (sec)": "{:,.0f}",
        "Service level": "{:.1%}",
    })
    # Newer pandas uses .map, older versions use .applymap
    colour = styled.map if hasattr(styled, "map") else styled.applymap
    st.dataframe(colour(colour_status, subset=["Status"]),
                 hide_index=True, width="stretch", height=420)
