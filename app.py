import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import subprocess
import sys
from pathlib import Path

st.set_page_config(page_title="Did free delivery pay off?", layout="wide")

NAVY, GREY, RED, INK = "#13315C", "#A9B8CC", "#B42318", "#0B2545"
GROUPS = {"control": ("Control", GREY), "free_delivery": ("Free delivery", NAVY)}
ROOT = Path(__file__).parent
CLEAN = ROOT / "data" / "orders_clean.csv.gz"

# ---------- page style (white cards on a grey page) ----------
st.markdown("""<style>
header[data-testid="stHeader"] {display:none;}
.block-container {padding:12px 16px; max-width:100%;}
[class*="st-key-card"] {background:#fff; border-radius:6px; padding:10px 12px;}
[class*="st-key-card_kpi"] {min-height:122px;}
[class*="st-key-card_chart"] {height:350px; overflow:hidden;}
.title {font-size:22px; font-weight:700; color:#0B2545;}
.head {font-size:13px; font-weight:700; color:#0B2545;}
.label {font-size:12px; color:#0B2545;}
.value {font-size:21px; font-weight:700; color:#0B2545;}
.note {font-size:11px; color:#64748B; line-height:1.4;}
</style>""", unsafe_allow_html=True)


def text(css, content):
    st.markdown(f'<div class="{css}">{content}</div>', unsafe_allow_html=True)


# ---------- 1. data ----------
@st.cache_data(show_spinner="Running the data pipeline...")
def load():
    if not CLEAN.exists():
        subprocess.run([sys.executable, str(ROOT / "pipeline.py")], check=True)
    d = pd.read_csv(CLEAN, parse_dates=["ts"])
    d["night"] = d.hour < 4
    return d


df = load()

# ---------- 2. header and filters ----------
with st.container(key="card_header"):
    h = st.columns([4, 1, 1, 1, 1, 1], vertical_alignment="center")
    with h[0]:
        text("title", "Did free delivery pay off?")
    city = h[1].selectbox("City", ["All cities"] + sorted(df.city.unique()), label_visibility="collapsed")
    band = h[2].selectbox("Hour band", ["Day and night", "Night", "Day"], label_visibility="collapsed")
    group = h[3].selectbox("Group", ["Both groups", "Control", "Free delivery"], label_visibility="collapsed")
    first = h[4].selectbox("From week", range(1, 17), index=8, format_func=lambda w: f"From week {w}",
                           label_visibility="collapsed")
    last = h[5].selectbox("To week", range(1, 17), index=15, format_func=lambda w: f"To week {w}",
                          label_visibility="collapsed")

shown = [g for g, (name, _) in GROUPS.items() if group in ("Both groups", name)]
base = df[df.experiment_group.isin(shown)]
if city != "All cities":
    base = base[base.city == city]
no_band = base[base.week.between(first, last)]   # used by the night vs day donut
if band != "Day and night":
    base = base[base.night == (band == "Night")]
data = base[base.week.between(first, last)]
if data.empty:
    st.info("No orders match these filters. Widen the week range or change a filter.")
    st.stop()


# ---------- 3. KPI cards ----------
def repeat_rate(d):
    n = d.groupby("customer_id").size()
    return 100 * (n >= 2).mean() if len(n) else np.nan


METRICS = [
    ("Orders", len, lambda v: f"{v:,.0f}"),
    ("Sales (GMV)", lambda d: d.gmv.sum(), lambda v: f"₹{v / 1e6:.2f} M"),
    ("Total margin", lambda d: d.margin.sum(), lambda v: f"₹{v / 1e6:.2f} M"),
    ("Margin per order", lambda d: d.margin.mean(), lambda v: f"₹{v:.1f}"),
    ("Average order value", lambda d: d.gmv.mean(), lambda v: f"₹{v:.0f}"),
    ("On-time rate", lambda d: 100 * d.on_time.mean(), lambda v: f"{v:.1f}%"),
    ("Repeat rate", repeat_rate, lambda v: f"{v:.2f}%"),
]
control = data[data.experiment_group == "control"]
free = data[data.experiment_group == "free_delivery"]
for i, (col, (name, calc, fmt)) in enumerate(zip(st.columns(7), METRICS)):
    with col, st.container(key=f"card_kpi{i}"):
        if group != "Both groups":
            main, note = fmt(calc(data)), group
        elif name == "Repeat rate":
            main = fmt(calc(data))
            note = f"Control {fmt(calc(control))}<br>Free delivery {fmt(calc(free))}"
        else:
            c, f = calc(control), calc(free)
            diff = f"{f - c:+.1f} points" if name == "On-time rate" else f"{100 * (f - c) / abs(c):+.1f}%"
            main, note = fmt(f), f"Control {fmt(c)}<br>Difference {diff}"
        text("label", name)
        text("value", main)
        text("note", note)


# ---------- 4. chart helpers ----------
def style(fig, height=285, legend=True):
    fig.update_layout(height=height, margin=dict(l=5, r=5, t=28 if legend else 5, b=5),
                      showlegend=legend, legend=dict(orientation="h", x=0.5, xanchor="center", y=1.12),
                      paper_bgcolor="white", plot_bgcolor="white", font=dict(color="#64748B", size=11),
                      hovermode="x unified")
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#E5E9F0", zeroline=False)
    return fig


def draw(fig, **kwargs):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, **kwargs)


def by_group(d, x, column, how, kind="bar", red_negative=False):
    fig = go.Figure()
    for g in shown:
        name, color = GROUPS[g]
        s = d[d.experiment_group == g].groupby(x)[column].agg(how)
        if kind == "line":
            fig.add_scatter(x=s.index, y=s.values, name=name, mode="lines", line=dict(color=color, width=2.5))
        else:
            colors = [RED if red_negative and v < 0 else color for v in s.values]
            fig.add_bar(x=s.index, y=s.values, name=name, marker_color=colors, legendgroup=name)
            if red_negative:  # keep the legend in group colours, not red
                fig.data[-1].showlegend = False
                fig.add_bar(x=[None], y=[None], name=name, marker_color=color, legendgroup=name)
    return fig


def card(column, key, title):
    box = column.container(key=f"card_chart_{key}")
    with box:
        if title:
            text("head", title)
    return box


# ---------- 5. first row of charts ----------
r1 = st.columns(4)
with card(r1[0], "a", "Orders by week"):
    fig = style(by_group(base, "week", "gmv", "size", "line"))
    fig.update_yaxes(tickformat=",")
    draw(fig)
with card(r1[1], "b", "Margin per order by week (₹)"):
    draw(style(by_group(base, "week", "margin", "mean", "line")))
with card(r1[2], "c", "Margin per order by hour of day (₹)"):
    draw(style(by_group(data, "hour", "margin", "mean", red_negative=True)))
with card(r1[3], "d", "Orders by hour of day"):
    fig = style(by_group(data, "hour", "gmv", "size"))
    fig.update_yaxes(tickformat=",")
    draw(fig)

# ---------- 6. second row of charts ----------
r2 = st.columns(4)
with card(r2[0], "e", "Total margin by city (₹)"):
    fig = style(by_group(data, "city", "margin", "sum"))
    fig.update_yaxes(tickformat=",")
    draw(fig)


def indian(n):
    s = str(int(n))
    head, tail = s[:-3], s[-3:]
    parts = []
    while head:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ",".join(parts + [tail])


with card(r2[1], "f", "Night vs day orders"):
    night, day = int(no_band.night.sum()), int((~no_band.night).sum())
    total = night + day
    fig = go.Figure(go.Pie(
        labels=[f"Night {100 * night / total:.2f}%", f"Day {100 * day / total:.2f}%"], values=[night, day],
        hole=0.68, sort=False, direction="clockwise", textinfo="none",
        marker=dict(colors=[NAVY, GREY], line=dict(color="white", width=2))))
    fig.add_annotation(text=f"<b style='font-size:20px'>{indian(total)}</b><br>orders", showarrow=False,
                       font=dict(color=INK))
    style(fig).update_layout(legend=dict(y=-0.08), hovermode="closest")
    draw(fig)


def city_clicked():
    points = st.session_state.city_chart.selection.points
    if points:
        st.session_state.drill = points[0]["x"]


with card(r2[2], "g", None):
    top = st.columns([3, 2], vertical_alignment="center")
    drill = top[1].selectbox("Drill into city", ["All cities"] + sorted(df.city.unique()), key="drill",
                             disabled=city != "All cities", label_visibility="collapsed")
    place = city if city != "All cities" else drill
    with top[0]:
        text("head", "Orders by city (click a bar)" if place == "All cities" else f"Orders by store in {place}")
    if place == "All cities":
        draw(style(by_group(data, "city", "gmv", "size"), 260).update_yaxes(tickformat=","),
             key="city_chart", on_select=city_clicked, selection_mode="points")
    else:
        draw(style(by_group(data[data.city == place], "store_id", "gmv", "size"), 260))

# ---------- 7. forecast: each future day = average of the same weekday in the last 4 weeks ----------
nights = df[df.night]


def forecast(history):
    week = history.iloc[-28:].to_numpy().reshape(4, 7).mean(axis=0)
    return np.tile(week, 4)


def daily(d):
    return d.groupby(d.ts.dt.normalize()).size().asfreq("D", fill_value=0)


series = {c: daily(nights[nights.city == c]) for c in sorted(df.city.unique())}
totals = {c: round(forecast(s).sum()) for c, s in series.items() if city in ("All cities", c)}
totals = dict(sorted(totals.items(), key=lambda kv: kv[1]))
# backtest: hide the last 4 weeks, forecast them, compare (all cities together)
all_days = daily(nights)
actual = all_days.iloc[-28:]
error = 100 * np.abs(forecast(all_days.iloc[:-28]) - actual).sum() / actual.sum()
start = all_days.index[-1] + pd.Timedelta(days=1)
end = start + pd.Timedelta(days=27)

with card(r2[3], "h", "Night order forecast, next 4 weeks"):
    text("value", f"<span style='font-size:30px'>{sum(totals.values()):,}</span>")
    text("note", f"night orders expected<br>{start:%d %b} to {end:%d %b} · backtest error {error:.1f}% (all cities)")
    fig = go.Figure(go.Bar(x=list(totals.values()), y=list(totals.keys()), orientation="h", marker_color=NAVY,
                           text=[f"<b>{v:,}</b>" for v in totals.values()], textposition="outside",
                           cliponaxis=False))
    style(fig, 200, legend=False).update_layout(margin=dict(r=45), hovermode="closest")
    fig.update_xaxes(visible=False)
    fig.update_yaxes(showgrid=False)
    draw(fig)


# ---------- 8. do night users also order more during the day? ----------
@st.cache_data
def day_orders():
    users = pd.read_csv(ROOT / "data" / "experiment_assignment.csv")
    after, before = df[df.week >= 9], df[df.week < 9]
    night_ids = set(after[after.night].customer_id)
    users["Users"] = np.where(users.customer_id.isin(night_ids), "Ordered at night", "Did not order at night")
    for name, d in [("Before launch", before), ("After launch", after)]:
        users[name] = users.customer_id.map(d[~d.night].groupby("customer_id").size()).fillna(0)
    return users.groupby("Users")[["Before launch", "After launch"]].mean().round(2).reset_index()


bonus = st.columns(2)
with bonus[0], st.container(key="card_day", height=360, border=False):
    text("head", "Do night users order more during the day too?")
    st.markdown("**No clear effect.** Day orders barely changed for night users.")
    t = day_orders()
    fig = go.Figure()
    for column, color in [("Before launch", GREY), ("After launch", NAVY)]:
        fig.add_bar(x=t.Users, y=t[column], name=column, marker_color=color,
                    text=t[column].map("{:.2f}".format), textposition="outside")
    style(fig, 190).update_yaxes(visible=False, range=[0, 4.8])
    draw(fig)
    text("note", "Day orders per user, 8 weeks before and after launch. Difference in change: -0.05 "
                 "(95% interval -0.11 to +0.01), not significant. Night users were not randomly chosen.")


# ---------- 9. ask the data (keyword based, no AI model) ----------
def answer(question):
    q = question.lower()
    words = [
        ("Margin per order", ["margin per order", "profit per order", "lose per order"]),
        ("Total margin", ["margin", "profit", "loss"]),
        ("Average order value", ["order value", "aov", "basket"]),
        ("On-time rate", ["on-time", "on time", "ontime"]),
        ("Repeat rate", ["repeat"]),
        ("Sales (GMV)", ["sales", "gmv", "revenue"]),
        ("Orders", ["how many orders", "number of orders", "orders"]),
    ]
    metric = next((name for name, keys in words if any(k in q for k in keys)), None)
    unsupported = ["why", "refund", "forecast", "next", "should", "store", "rider", "customer", "hour",
                   "week", "month", "yesterday", "today", "best", "worst", "highest", "lowest", "most", "least"]
    if metric is None or any(w in q for w in unsupported):
        return ("I can answer orders, sales, margin, margin per order, order value, on-time rate and repeat rate. "
                "You can add a city, night or day, and free delivery or control. "
                "Example: *margin per order at night in Mumbai*.")
    d = df[df.week >= 9]
    scope = []
    cities = [c for c in sorted(df.city.unique()) if c.lower() in q]
    if cities:
        d = d[d.city.isin(cities)]
        scope.append(" and ".join(cities))
    night, day = "night" in q, "day" in q.replace("today", "")
    if night != day:
        d = d[d.night == night]
        scope.append("night orders" if night else "day orders")
    free, ctrl = "free" in q, "control" in q
    if free != ctrl:
        d = d[d.experiment_group == ("free_delivery" if free else "control")]
        scope.append("free delivery group" if free else "control group")
    if d.empty:
        return "No orders match that question."
    _, calc, fmt = next(m for m in METRICS if m[0] == metric)
    return f"**{metric}: {fmt(calc(d))}** ({', '.join(scope) or 'all orders'}, since launch)"


EXAMPLES = ["Orders in Mumbai", "Sales in Bengaluru", "On-time at night"]


def pick(example):
    st.session_state.asked = example


def typed():
    st.session_state.asked = st.session_state.box


with bonus[1], st.container(key="card_ask", height=360, border=False):
    text("head", "Ask the data")
    text("note", "Pick an example or type a question. Answers cover the weeks since launch.")
    for i, (column, example) in enumerate(zip(st.columns(3), EXAMPLES)):
        column.button(example, key=f"ex{i}", on_click=pick, args=(example,), width="stretch")
    st.chat_input("Type your question", key="box", on_submit=typed)
    if "asked" in st.session_state:
        with st.chat_message("user"):
            st.write(st.session_state.asked)
        with st.chat_message("assistant"):
            st.markdown(answer(st.session_state.asked))
