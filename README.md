# Contact Centre Staffing Analysis: Erlang C Model (Excel, Python and AI)

**Author:** Ese Okposio
**Tools:** Microsoft Excel (LET, SEQUENCE, POISSON.DIST, SUMIFS, conditional formatting, combo charts) · Python (pandas) · Streamlit · Altair · OpenAI API
**Data:** Simulated. One week of half-hour interval data for a fictional contact centre. No real company or client data is used.

---

## The question

A contact centre is hitting its service-level target for the week. Is it staffed correctly, or is the weekly average hiding problems?

## Headline finding

The centre achieved **84.1%** of calls answered within 20 seconds for the week, beating its 80/20 target. Underneath that average, the schedule doesn't match demand:

- **Monday 09:30–11:30 was understaffed by 3–5 agents per interval.** Service level fell as low as **38%**, and Monday finished at **76%**, the only day below target.
- At the same time, **102 surplus agent hours were scheduled across the week, costing about $3,264 per week (about $170K annualized).** The surplus was concentrated on Wednesday afternoon (35.5 hours) and Friday.
- The week's **22 shortfall hours equal only about 22% of the surplus hours.**

**Recommendation:** The gap can be closed **without new hires** by moving existing hours from Wednesday afternoon and Friday evening into Monday morning, and by reviewing shift start times each week against the interval-level Erlang C requirement.

---

## What's in this project

The same analysis is built three ways, and each layer is checked against the one before it.

| Layer | What it does |
|---|---|
| **1. Excel model** | The full Erlang C calculation for every interval, a daily roll-up and a dashboard with a written recommendation |
| **2. Python engine** | The same maths rebuilt in Python, with a test script that confirms it matches Excel exactly |
| **3. Interactive app** | A Streamlit web app with what-if sliders, live KPIs and charts, plus an AI analyst that explains each scenario in plain English |

### Project structure

```
Erlang_C_Staffing_Model/
├── README.md
├── excel/
│   └── Erlang_C_Staffing_Model.xlsx
├── data/
│   └── interval_data.csv          the simulated week (136 intervals)
└── app/
    ├── erlang_engine.py           Erlang C maths, one function per Excel column
    ├── verify.py                  checks Python against the Excel results
    ├── ai_assistant.py            builds the AI briefing and calls OpenAI
    ├── app.py                     the Streamlit app
    └── requirements.txt
```

---

## Dataset

| Item | Value |
|---|---|
| Period | Mon 11 Jan – Sat 16 Jan 2027 |
| Intervals | 136 half-hour intervals (Mon–Fri 08:00–20:00, Sat 09:00–17:00) |
| Calls offered | 12,578 |
| Fields | Date, day, interval start/end, calls offered, average handle time (AHT, seconds), scheduled agents |

### Assumptions

| Assumption | Value |
|---|---|
| Service-level target | 80% of calls answered within 20 seconds |
| Interval length | 1,800 seconds (30 minutes) |
| Shrinkage | 30% (breaks, coaching, meetings, absence) |
| Loaded cost per agent hour | $32 |
| "On target" buffer | A staffing gap of 0 to +2 agents |

In Excel these are editable on the Assumptions sheet. In the app they are sliders.

---

## Method

The model works through each 30-minute interval in five steps.

1. **Traffic intensity (Erlangs).** Calls × AHT ÷ interval length: how many agents' worth of work arrives.
2. **Net agents.** Scheduled agents × (1 − shrinkage), rounded down: the agents actually available to take calls.
3. **Erlang C service level.** The probability a caller has to wait, converted to the share of calls answered within 20 seconds and the average speed of answer (ASA).
4. **Required agents.** The smallest number of agents that meets the 80/20 target, grossed up for shrinkage to give the number that needed to be **scheduled**. In Excel this is a single `LET` + `SEQUENCE` formula that tests 60 agent counts at once.
5. **Gap and impact.** Scheduled minus required gives the staffing gap. Each interval is classed as **Understaffed**, **On target** or **Overstaffed**, then turned into surplus hours, shortfall hours, calls answered late and surplus cost.

---

## Results by day

| Day | Calls | Calls answered late | Service level | Surplus hrs | Shortfall hrs | Surplus cost |
|---|---|---|---|---|---|---|
| Monday | 2,638 | 633 | **76.0%** | 10.0 | **11.0** | $320 |
| Tuesday | 2,311 | 339 | 85.3% | 14.0 | 3.0 | $448 |
| Wednesday | 2,242 | 283 | 87.4% | **35.5** | 3.5 | **$1,136** |
| Thursday | 2,171 | 321 | 85.2% | 11.0 | 1.5 | $352 |
| Friday | 2,302 | 313 | 86.4% | 23.5 | 3.0 | $752 |
| Saturday | 914 | 112 | 87.8% | 8.0 | 0.0 | $256 |
| **Week** | **12,578** | **2,001** | **84.1%** | **102.0** | **22.0** | **$3,264** |

17 of 136 intervals missed the 80% target.

---

## Excel workbook

| Sheet | Contents |
|---|---|
| **README** | Purpose, column definitions, colour key |
| **Dashboard** | KPI tiles, service level by day vs target, scheduled vs required agents by interval, key insights |
| **Assumptions** | Editable inputs. Every calculation references these, so changing one updates the whole model |
| **Interval_Data** | Raw data plus the Erlang C engine, staffing gap and impact columns for all 136 intervals |
| **Daily_Summary** | Daily and weekly roll-up feeding the dashboard |

---

## Python engine and verification

`erlang_engine.py` rebuilds every Excel calculation in Python. Each function is labelled with the Excel column it reproduces, so the two can be compared line by line.

`verify.py` runs the Python model and checks ten results against the Excel workbook: interval service levels, required agents, staffing gaps, daily and weekly service level, surplus and shortfall hours, surplus cost and the number of intervals below target. **All ten match.**

One detail mattered here. Python's floating-point maths computes 21 ÷ 0.7 as 30.000000000000004, which would round *up* to 31 agents, while Excel correctly gives 30. The engine rounds away these tiny errors before rounding up or down, so it agrees with Excel exactly.

---

## Interactive app

The Streamlit app turns the model into a what-if tool. The agent schedule stays fixed; the sliders change demand and targets so you can see how well the current schedule copes.

**Controls:** call volume change, handle time change, service-level target, shrinkage, cost per agent hour, and a day filter.

**Outputs:** KPI tiles that show the change from the original week, service level by day against the target, scheduled vs required agents by interval, findings that rewrite themselves for each scenario, a daily summary table and a colour-coded interval table.

### What the scenarios show

| Scenario | Service level | Intervals below target | Shortfall hrs | Surplus hrs | Verdict |
|---|---|---|---|---|---|
| Original week | 84.1% | 17 of 136 | 22.0 | 102.0 | Move existing hours, no hiring |
| Call volume +20% | 33.2% | 119 of 136 | 325.0 | 12.5 | Extra capacity needed |
| Call volume −10% (75% target) | 94.6% | 0 of 136 | 0.0 | 322.5 | Up to $10,320/week of overcapacity |

A 20% rise in calls doesn't cut service by 20%: it drops from 84% to 33%. Queues are non-linear, which is why interval-level staffing matters more than weekly averages.

---

## AI analyst

The app includes an **"Explain this scenario"** button and a question box powered by the OpenAI API. It returns a short consultant-style briefing: what's happening, why it matters, and a recommendation.

**Design principle: the model decides, the AI explains.**

- Every number comes from the Erlang C engine. The AI receives a summary of the results and is told to use only those numbers.
- The model itself calculates the **capacity verdict** (whether existing surplus can cover the shortfall) and the **hours needed per day**, and passes them to the AI. The AI does not do any maths of its own.
- A **"See exactly what the AI receives"** panel shows the full input, so every statement can be traced back to the data.

**Why this design:** the first version let the AI interpret the raw numbers. It recommended hiring extra agents when the data showed the surplus was five times the shortfall, and it confused agents with agent hours. Moving the capacity decision and the hour calculations into the model fixed both problems. The AI now recommends redistribution for the original week and extra capacity for the +20% scenario, matching the model in both cases.

AI output should still be reviewed by a person. For example, in the original week it suggests covering Monday's 11 shortfall hours from Monday's own surplus, which is only 10 hours, so about one hour would need to come from another day.

---

## How to run it

**Excel:** open `excel/Erlang_C_Staffing_Model.xlsx`. It opens on the Dashboard. Change the yellow cells on the Assumptions sheet to test different targets.

**Python app** (requires Python 3.9+):

```
cd app
pip install -r requirements.txt
python verify.py          # optional: confirm Python matches Excel
streamlit run app.py
```

The app opens in your browser. To use the AI analyst, paste an OpenAI API key into the box in the app, or save it in `.streamlit/secrets.toml`:

```
OPENAI_API_KEY = "your-key-here"
OPENAI_MODEL = "gpt-4o-mini"      # optional; this is the default
```

**Never commit your API key.** The included `.gitignore` keeps `secrets.toml` out of the repository.

---

## Limitations

- **Erlang C assumes callers never hang up.** In reality some callers abandon, so Erlang C tends to slightly *overstate* the staff needed. An Erlang A model would account for abandonment.
- **The analysis is interval by interval.** Real schedules are built from shifts with fixed lengths, breaks and labour rules, so not every surplus half-hour can be moved freely.
- **Calls are assumed to arrive randomly (Poisson) within each interval**, with a constant average handle time per interval.
- **The schedule is fixed in the app.** Scenarios change demand and targets, not the roster.
- **AI explanations are drafts.** They are grounded in the model's numbers but should be reviewed before being shared.
- **The data is simulated.** The patterns (mid-morning peaks, heavier Mondays, quieter evenings) are realistic, but the numbers are illustrative.

## Next steps

- Extend to **Erlang A** to account for callers who hang up.
- Add **shift-based schedule optimization** that suggests specific shift start-time changes.
- Let users **upload their own interval data** to the app.
