"""
AI analyst for the Erlang C app.

Turns the model's results into a short, factual briefing for OpenAI,
then asks it to explain the scenario like a workforce consultant.
The AI never does the maths: every number comes from the Erlang C
engine, and the AI is told to use only those numbers.
"""

SYSTEM_PROMPT = """You are a workforce management consultant advising a \
contact centre operations leader. You are given the results of an Erlang C \
staffing model for one week.

Rules:
- Use ONLY the numbers provided. Never invent or estimate figures.
- Write in plain business English for a manager, not a statistician.
- Be specific: name days, intervals, hours and dollar amounts.
- Size recommendations using HOURS NEEDED exactly as given, per day (moved from surplus intervals, plus extra capacity only if the verdict says so). \
Do not make up or convert numbers of agents or hours yourself.
- Follow the CAPACITY VERDICT provided. Only recommend hiring or adding \
staff if the verdict says the shortfall exceeds the surplus.
- Keep it under 220 words.

Structure your answer with these three bold headings:
**What's happening**: 2-3 sentences on overall performance and the key gap.
**Why it matters**: the service and cost impact.
**Recommendation**: 2-3 concrete actions (for example, moving hours between \
specific days or times, or adding capacity if the shortfall exceeds the \
surplus).

The data is simulated. Erlang C assumes callers never hang up, so it can \
slightly overstate the staff needed; mention this only if it is relevant."""


def build_context(res, week, settings):
    """Summarise the current scenario as plain text for the AI."""
    tot = week.loc["Week Total"]
    lines = [
        "SCENARIO SETTINGS",
        f"- Call volume change: {settings['volume_pct']:+d}%",
        f"- Handle time (AHT) change: {settings['aht_pct']:+d}%",
        f"- Service level target: {settings['sl_target']:.0%} of calls "
        f"answered within {settings['answer_seconds']} seconds",
        f"- Shrinkage: {settings['shrinkage']:.0%}",
        f"- Loaded cost per agent hour: ${settings['cost_per_hour']:.2f}",
        "- The agent schedule is fixed; only demand and targets change.",
        "",
        "WEEK TOTALS",
        f"- Calls offered: {tot['calls_offered']:,.0f}",
        f"- Service level achieved: {tot['service_level']:.1%}",
        f"- Intervals below target: {int((~res['meets_target']).sum())} "
        f"of {len(res)}",
        f"- Surplus agent hours: {tot['surplus_hours']:.1f} "
        f"(cost ${tot['surplus_cost']:,.0f})",
        f"- Shortfall agent hours: {tot['shortfall_hours']:.1f}",
        "",
        "BY DAY (service level | surplus hrs | shortfall hrs | surplus cost)",
    ]
    for day, row in week.drop("Week Total").iterrows():
        lines.append(
            f"- {day}: {row['service_level']:.1%} | {row['surplus_hours']:.1f} | "
            f"{row['shortfall_hours']:.1f} | ${row['surplus_cost']:,.0f}"
        )

    short, surplus = tot["shortfall_hours"], tot["surplus_hours"]
    lines += ["", "CAPACITY VERDICT (calculated by the model)"]
    if short == 0:
        lines.append(f"- No shortfall. Up to {surplus:.1f} surplus hours could "
                     "be released or redeployed. No extra staff needed.")
    elif surplus >= short:
        lines.append(f"- Shortfall ({short:.1f} hrs) is {short / surplus:.1%} of "
                     f"the surplus ({surplus:.1f} hrs). The gap can be closed by "
                     "moving existing hours. No extra staff needed.")
    else:
        lines.append(f"- Shortfall ({short:.1f} hrs) exceeds the surplus "
                     f"({surplus:.1f} hrs) by {short - surplus:.1f} hrs. Moving "
                     "hours is not enough; extra capacity is needed.")
    if short > 0:
        need = week.drop("Week Total")
        need = need[need["shortfall_hours"] > 0]["shortfall_hours"]
        lines.append(f"- HOURS NEEDED in short intervals to close every gap: {short:.1f} in total ("
                     + ", ".join(f"{d} {h:.1f}" for d, h in need.items()) + ")")
    lines.append("- Units: the staffing gap is in agents per 30-minute interval. "
                 "1 agent for one interval = 0.5 agent hours.")

    worst = res.nsmallest(5, "service_level")
    lines += ["", "5 WEAKEST INTERVALS (service level, staffing gap in agents)"]
    for _, r in worst.iterrows():
        lines.append(f"- {r['label']}: {r['service_level']:.0%}, gap {r['gap']:+d}")

    most_over = res.nlargest(5, "gap")
    lines += ["", "5 MOST OVERSTAFFED INTERVALS (gap in agents)"]
    for _, r in most_over.iterrows():
        lines.append(f"- {r['label']}: {r['gap']:+d} agents")

    return "\n".join(lines)


def ask_ai(api_key, model, context, question=None):
    """Send the scenario to OpenAI and return the text answer."""
    from openai import OpenAI  # imported here so the app runs without it

    client = OpenAI(api_key=api_key)
    user_msg = "Here are this week's Erlang C results:\n\n" + context
    if question:
        user_msg += (f"\n\nThe operations leader asks: {question}\n"
                     "Answer the question directly using the numbers above. "
                     "You do not need the three headings for a question.")
    else:
        user_msg += "\n\nExplain this scenario."

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0.3,
    )
    return response.choices[0].message.content
