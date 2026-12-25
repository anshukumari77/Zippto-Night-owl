import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl — Executive Analytics & Decision Dashboard",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW = BASE_DIR / "data" / "raw"
DATA_PROC = BASE_DIR / "data" / "processed"


@st.cache_data(show_spinner="Loading cleaned Zippto Night Owl dataset...")
def load_data():
    con = duckdb.connect()
    orders = con.execute(
        f"SELECT * FROM read_parquet('{(DATA_PROC / 'cleaned_orders.parquet').as_posix()}')"
    ).fetchdf()
    stores = pd.read_csv(DATA_RAW / "stores.csv")
    rider_cost = pd.read_csv(DATA_RAW / "cost_rider_by_hour.csv")
    exp = pd.read_csv(DATA_RAW / "experiment_assignment.csv")
    with open(DATA_RAW / "cost_sheet.json") as f:
        cs = json.load(f)

    orders = orders.merge(rider_cost, left_on="order_hour", right_on="hour", how="left")
    orders = orders.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    orders["packaging_cost"] = cs["packaging_cost_per_order"]
    orders["net_revenue"] = cs["gross_margin_on_goods"] * (orders["gmv"] - orders["discount"]) + orders["delivery_fee"]
    orders["var_cm"] = orders["net_revenue"] - orders["rider_cost_per_order"] - orders["packaging_cost"]
    orders["hour_band"] = np.select(
        [
            orders["order_hour"].between(0, 3),
            orders["order_hour"].between(4, 5),
            orders["order_hour"].between(6, 21),
        ],
        ["00-04 Night", "04-06 Early Morning", "06-22 Day Core"],
        default="22-24 Late Evening",
    )

    audit = pd.read_csv(DATA_PROC / "data_quality_audit.csv")
    q_answers = pd.read_csv(DATA_PROC / "business_questions_answers.csv")
    exp_summary = pd.read_csv(DATA_PROC / "experiment_summary.csv")
    exp_weekly = pd.read_csv(DATA_PROC / "experiment_weekly_novelty.csv")
    halo = pd.read_csv(DATA_PROC / "daytime_halo_summary.csv")
    forecast = pd.read_csv(DATA_PROC / "night_demand_forecast.csv")
    return orders, stores, exp, cs, audit, q_answers, exp_summary, exp_weekly, halo, forecast


orders, stores, exp, cs, audit, q_answers, exp_summary, exp_weekly, halo, forecast = load_data()

# --- Sidebar Navigation & Global Filters ---
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("Round 2 Analytics · Anshu Kumari")

section = st.sidebar.radio(
    "Navigate Section",
    [
        "Executive Overview & 12 Questions",
        "M1: Data Quality Audit",
        "M2: Unit Economics & Store Drill-Down",
        "M4: Experiment & Novelty Decay",
        "Break-Even Policy Simulator",
        "Bonus: Habit Halo & 4-Wk Forecast",
        "Ask the Data (Live DuckDB SQL)",
    ],
)

st.sidebar.divider()
st.sidebar.subheader("Global Filters")
since_launch_only = st.sidebar.checkbox("Since Launch Only (Weeks 9–16)", value=True)
cities = st.sidebar.multiselect("City", sorted(orders["city"].unique()), default=sorted(orders["city"].unique()))
hour_bands = st.sidebar.multiselect(
    "Hour Band",
    ["00-04 Night", "04-06 Early Morning", "06-22 Day Core", "22-24 Late Evening"],
    default=["00-04 Night", "04-06 Early Morning", "06-22 Day Core", "22-24 Late Evening"],
)
week_min, week_max = int(orders["week_num"].min()), int(orders["week_num"].max())
week_range = st.sidebar.slider("Week Range", week_min, week_max, (9 if since_launch_only else 1, 16))
exp_groups = st.sidebar.multiselect(
    "Experiment Group",
    ["free_delivery", "control"],
    default=["free_delivery", "control"],
)

mask = (
    orders["city"].isin(cities)
    & orders["hour_band"].isin(hour_bands)
    & orders["week_num"].between(week_range[0], week_range[1])
    & orders["experiment_group"].isin(exp_groups)
)
if since_launch_only:
    mask &= orders["since_launch"]

fdf = orders[mask]

# --- Dynamic KPI Header ---
st.title("Zippto Night Owl: Profitability, Experiment & Strategy")
n_orders = len(fdf)
net_gmv = fdf["net_gmv"].sum()
aov = fdf["gmv"].mean() if n_orders else 0.0
on_time_pct = 100.0 * fdf["is_on_time"].mean() if n_orders else 0.0

# Night store fixed cost allocation for filtered slice
n_nights = fdf.loc[fdf["since_launch"], "order_date"].nunique() if fdf["since_launch"].any() else 0
n_night_stores = stores[(stores["night_enabled"]) & (stores["city"].isin(cities))].shape[0]
night_store_cost_slice = (
    n_night_stores * n_nights * cs["night_store_cost_per_store_per_night_inr"]
    if ("00-04 Night" in hour_bands and n_nights > 0)
    else 0.0
)
# Scale store cost proportionally if filtering to a single experiment group (50/50 split)
if len(exp_groups) == 1:
    night_store_cost_slice *= 0.5
total_cm = fdf["var_cm"].sum() - night_store_cost_slice
cm_per_order = total_cm / n_orders if n_orders else 0.0

night_sub = fdf[fdf["is_night"]]
if len(night_sub) > 0:
    cust_n = night_sub.groupby("customer_id")["order_id"].count()
    repeat_pct = 100.0 * (cust_n >= 2).mean()
else:
    repeat_pct = 0.0

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Delivered Orders", f"{n_orders:,}")
k2.metric("Net GMV", f"₹{net_gmv/1e6:.2f}M")
k3.metric("AOV (GMV)", f"₹{aov:.2f}")
k4.metric("CM / Order", f"₹{cm_per_order:.2f}")
k5.metric("On-Time %", f"{on_time_pct:.2f}%")
k6.metric("Night Repeat Rate", f"{repeat_pct:.2f}%")

st.divider()

if section == "Executive Overview & 12 Questions":
    st.subheader("Executive Verdict: Night Orders Lose ₹21.52/Order; Free Delivery Novelty Decayed to 0%")
    st.info(
        "**Recommendation:** End the blanket free-delivery waiver immediately, introduce a **₹25 delivery fee + ₹399 minimum order value** "
        "(or ₹499 for free delivery) during 00:00–04:00 IST, and pause/consolidate low-density night dark stores in **Hyderabad (-₹52.14/order)** "
        "and **Gurugram (-₹50.65/order)** while scaling Bengaluru (-₹1.77/order)."
    )
    c1, c2 = st.columns(2)
    with c1:
        by_city_win = fdf.groupby(["city", "time_window"], as_index=False)["net_gmv"].sum()
        fig = px.bar(by_city_win, x="city", y="net_gmv", color="time_window", barmode="group", title="Net GMV by City & Time Window (Filtered)")
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        by_wk = fdf.groupby(["week_num", "time_window"], as_index=False)["order_id"].count()
        fig2 = px.line(by_wk, x="week_num", y="order_id", color="time_window", markers=True, title="Weekly Delivered Orders Trend")
        st.plotly_chart(fig2, use_container_width=True)

    st.subheader("M3: The 12 Business Questions (Verified Answer Table)")
    st.dataframe(q_answers, use_container_width=True, hide_index=True)

elif section == "M1: Data Quality Audit":
    st.subheader("M1: Data Quality Audit & Deterministic Cleaning Pipeline")
    st.dataframe(audit, use_container_width=True, hide_index=True)
    st.markdown(
        "- **Mixed UTC/IST Timestamps:** `102,224` `legacy_pos` rows were stamped in UTC (`...Z`) and converted to `Asia/Kolkata` (+05:30) *before* midnight-window tagging.\n"
        "- **City Spellings:** `102,359` rows standardized (`Bangalore/BLR` → `Bengaluru`, `Bombay/mumbai` → `Mumbai`, `Gurgaon/gurugram` → `Gurugram`, `Hyd/hyderabad` → `Hyderabad`).\n"
        "- **Test Orders:** `917` rows with `is_test = TRUE` removed.\n"
        "- **Duplicates:** `3,685` duplicate `order_id` rows removed (exact + cross-system `app` vs `legacy_pos`).\n"
        "- **Refunds (`-R`):** `10,005` unique refund rows stripped of `-R` and linked to their parent `DELIVERED` order timestamp so night/day attribution is exact."
    )

elif section == "M2: Unit Economics & Store Drill-Down":
    st.subheader("M2: Contribution Margin Waterfall by Hour Band & City")
    hb_df = pd.read_csv(DATA_PROC / "unit_economics_by_hour_band.csv")
    cw_df = pd.read_csv(DATA_PROC / "unit_economics_by_city_window.csv")

    c1, c2 = st.columns(2)
    with c1:
        fig_hb = px.bar(
            hb_df, x="hour_band", y="cm_per_order", color="cm_per_order",
            color_continuous_scale="RdYlGn", title="Contribution Margin / Order by Hour Band (Since Launch)",
            text_auto=".2f"
        )
        st.plotly_chart(fig_hb, use_container_width=True)
    with c2:
        night_cw = cw_df[cw_df["time_window"] == "Night (00-04)"].sort_values("cm_per_order")
        fig_cw = px.bar(
            night_cw, x="cm_per_order", y="city", orientation="h",
            title="Night CM / Order by City (Hyderabad Worst at -₹52.14)", text_auto=".2f",
            color_discrete_sequence=["#d62728"]
        )
        st.plotly_chart(fig_cw, use_container_width=True)

    st.markdown("#### Hour-Band Unit Economics Table (Since Launch)")
    st.dataframe(hb_df.round(2), use_container_width=True, hide_index=True)

    st.markdown("#### Store-Level Night Drill-Down (Filtered)")
    store_agg = (
        fdf[fdf["is_night"]]
        .groupby(["store_id", "city"], as_index=False)
        .agg(night_orders=("order_id", "count"), avg_gmv=("gmv", "mean"), var_cm_sum=("var_cm", "sum"))
    )
    if len(store_agg) > 0 and n_nights > 0:
        store_agg["fixed_cost"] = n_nights * cs["night_store_cost_per_store_per_night_inr"] * (0.5 if len(exp_groups) == 1 else 1.0)
        store_agg["cm_per_order"] = (store_agg["var_cm_sum"] - store_agg["fixed_cost"]) / store_agg["night_orders"]
        store_agg["orders_per_night"] = store_agg["night_orders"] / n_nights
        st.dataframe(store_agg.sort_values("cm_per_order").round(2), use_container_width=True, hide_index=True)
    else:
        st.warning("No night orders in current filter selection.")

elif section == "M4: Experiment & Novelty Decay":
    st.subheader("M4: Free Delivery Experiment Readout & Novelty Decay")
    st.markdown(
        "**Randomization Validated:** 21,098 `free_delivery` (50.23%) vs 20,902 `control` (49.77%), SRM χ² p = 0.338; "
        "pre-launch (Weeks 1–8) AA orders/user balanced (3.4076 vs 3.4141, p = 0.72)."
    )
    st.dataframe(exp_summary, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        fig_wk = go.Figure()
        fig_wk.add_trace(go.Scatter(x=exp_weekly["week_num"], y=exp_weekly["free_delivery"], mode="lines+markers", name="Free Delivery"))
        fig_wk.add_trace(go.Scatter(x=exp_weekly["week_num"], y=exp_weekly["control"], mode="lines+markers", name="Control"))
        fig_wk.update_layout(title="Weekly Night Orders per Assigned User", xaxis_title="Week", yaxis_title="Orders / User")
        st.plotly_chart(fig_wk, use_container_width=True)
    with c2:
        fig_lift = px.bar(
            exp_weekly, x="week_num", y="lift_pct", text_auto=".1f",
            title="Novelty Decay: Weekly % Lift (36.6% in Wk 9 → -0.03% in Wk 16)",
            color="lift_pct", color_continuous_scale="RdYlGn"
        )
        st.plotly_chart(fig_lift, use_container_width=True)

elif section == "Break-Even Policy Simulator":
    st.subheader("Interactive Break-Even Policy Simulator (Night 00:00–04:00 IST)")
    c1, c2, c3, c4 = st.columns(4)
    sim_city = c1.selectbox("City Scope", ["All 4 Cities", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])
    sim_deliv_fee = c2.slider("Night Delivery Fee (₹)", 0, 50, 25, step=5)
    sim_aov = c3.slider("Target Night AOV (₹)", 350, 800, 550, step=25)
    sim_store_cost = c4.slider("Night Store Fixed Cost / Night (₹)", 1000, 3000, 2300, step=100)

    night_base = orders[(orders["since_launch"]) & (orders["is_night"])]
    if sim_city != "All 4 Cities":
        night_base = night_base[night_base["city"] == sim_city]
        n_st = stores[(stores["night_enabled"]) & (stores["city"] == sim_city)].shape[0]
    else:
        n_st = stores[stores["night_enabled"]].shape[0]

    avg_disc = night_base["discount"].mean()
    avg_rider = night_base["rider_cost_per_order"].mean()
    pkg = cs["packaging_cost_per_order"]
    sim_net_rev = cs["gross_margin_on_goods"] * (sim_aov - avg_disc) + sim_deliv_fee
    sim_var_cm = sim_net_rev - avg_rider - pkg
    orders_per_store_night = len(night_base) / (n_st * 56)
    sim_fixed_per_ord = sim_store_cost / orders_per_store_night if orders_per_store_night > 0 else 0
    sim_cm = sim_var_cm - sim_fixed_per_ord
    be_orders_per_store_night = sim_store_cost / sim_var_cm if sim_var_cm > 0 else np.inf

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Simulated Var. CM / Order", f"₹{sim_var_cm:.2f}")
    m2.metric("Current Orders / Store-Night", f"{orders_per_store_night:.1f}")
    m3.metric("Break-Even Orders / Store-Night", f"{be_orders_per_store_night:.1f}" if np.isfinite(be_orders_per_store_night) else "Unreachable")
    m4.metric("Simulated Net CM / Order", f"₹{sim_cm:.2f}", delta=f"{sim_cm - (-21.52):.2f} vs Baseline")

elif section == "Bonus: Habit Halo & 4-Wk Forecast":
    st.subheader("Bonus 1: Daytime Habit Halo Check")
    st.dataframe(halo, use_container_width=True, hide_index=True)
    st.caption("Neither Observational DiD (p = 0.089) nor Causal ITT (p = 0.275) shows a statistically significant daytime habit halo.")

    st.subheader("Bonus 2: 4-Week Night Demand Forecast (Holdout MAPE = 4.41%)")
    weekly_fc = forecast.groupby("week_num", as_index=False)["forecast_night_orders"].sum()
    c1, c2 = st.columns([2, 1])
    with c1:
        fig_fc = px.line(forecast, x="order_date", y="forecast_night_orders", title="28-Day Daily Night Demand Forecast (Weeks 17–20)")
        st.plotly_chart(fig_fc, use_container_width=True)
    with c2:
        st.dataframe(weekly_fc.round(1), use_container_width=True, hide_index=True)

elif section == "Ask the Data (Live DuckDB SQL)":
    st.subheader("Ask the Data — Live DuckDB Query Engine")
    presets = {
        "City Night vs Day Orders & Net GMV": "SELECT city, time_window, COUNT(*) AS orders, ROUND(SUM(net_gmv), 2) AS net_gmv FROM cleaned_orders WHERE since_launch = TRUE GROUP BY 1, 2 ORDER BY 1, 2",
        "Promo Code Usage at Night": "SELECT promo_code, COUNT(*) AS orders, ROUND(AVG(gmv), 2) AS aov, ROUND(AVG(discount), 2) AS avg_disc FROM cleaned_orders WHERE since_launch = TRUE AND is_night = TRUE GROUP BY 1 ORDER BY 2 DESC",
        "Top 10 Night Stores by Volume": "SELECT store_id, city, COUNT(*) AS night_orders, ROUND(AVG(gmv), 2) AS aov FROM cleaned_orders WHERE since_launch = TRUE AND is_night = TRUE GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 10",
    }
    choice = st.selectbox("Quick Question Templates", list(presets.keys()))
    sql_input = st.text_area("DuckDB SQL Query (tables: cleaned_orders, stores, exp)", value=presets[choice], height=110)
    if st.button("Run Query"):
        try:
            con = duckdb.connect()
            con.register("cleaned_orders", orders)
            con.register("stores", stores)
            con.register("exp", exp)
            res = con.execute(sql_input).fetchdf()
            st.dataframe(res, use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"SQL Error: {exc}")
