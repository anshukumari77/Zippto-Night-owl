import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl — Unit Economics & Experiment Intelligence",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW = BASE_DIR / "data" / "raw"
DATA_PROC = BASE_DIR / "data" / "processed"

# Custom CSS for Hero Banner, Pill Buttons, KPI Cards, and Executive Callouts
st.markdown(
    """
    <style>
    .hero-banner {
        background: linear-gradient(135deg, #0f2942 0%, #1e4d7b 100%);
        padding: 1.25rem 1.5rem;
        border-radius: 12px;
        color: #ffffff;
        margin-bottom: 0.9rem;
        box-shadow: 0 4px 12px rgba(15, 41, 66, 0.15);
    }
    .hero-banner h2 { margin: 0 0 0.25rem 0; font-size: 1.45rem; color: #ffffff; }
    .hero-banner p { margin: 0; font-size: 0.9rem; color: #dbeafe; }
    .callout-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 0.95rem 1.1rem;
        box-shadow: 0 1px 4px rgba(0,0,0,0.04);
        height: 100%;
    }
    .callout-red { border-left: 4px solid #dc2626; }
    .callout-amber { border-left: 4px solid #d97706; }
    .callout-green { border-left: 4px solid #16a34a; }
    .callout-tag { font-size: 0.72rem; font-weight: 700; letter-spacing: 0.04em; color: #64748b; text-transform: uppercase; margin-bottom: 0.25rem; }
    .callout-title { font-size: 1.02rem; font-weight: 700; color: #0f172a; margin-bottom: 0.35rem; }
    .callout-body { font-size: 0.84rem; color: #475569; line-height: 1.4; }
    div[data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 0.75rem 0.9rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.03);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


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

TABS = [
    "🏠 Overview",
    "✅ M1 Data Quality",
    "✅ M2 Unit Economics",
    "✅ M3 12 Questions",
    "✅ M4 Experiment",
    "✅ M5 Drill-Down & Sim",
    "✅ M6 CFO Memo",
    "✅ M7 AI Judgment",
    "🌟 Bonus: Halo · Forecast · Chat",
]
if "active_tab" not in st.session_state:
    st.session_state.active_tab = TABS[0]

# --- Sidebar Interactive Slice Filters ---
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("Interactive Slice Filters — update KPIs, charts, and drill-downs. · Anshu Kumari")

preset = st.sidebar.selectbox(
    "Quick Slice Preset",
    [
        "Post-Launch All Orders (Weeks 9–16)",
        "Post-Launch Night Only (00:00–04:00)",
        "Post-Launch Day Only (04:00–24:00)",
        "All 16 Weeks (Full Dataset)",
    ],
)
if preset == "Post-Launch All Orders (Weeks 9–16)":
    def_weeks, def_win = list(range(9, 17)), ["Night (00-04)", "Day (04-24)"]
elif preset == "Post-Launch Night Only (00:00–04:00)":
    def_weeks, def_win = list(range(9, 17)), ["Night (00-04)"]
elif preset == "Post-Launch Day Only (04:00–24:00)":
    def_weeks, def_win = list(range(9, 17)), ["Day (04-24)"]
else:
    def_weeks, def_win = list(range(1, 17)), ["Night (00-04)", "Day (04-24)"]

weeks_sel = st.sidebar.multiselect("Weeks (1–16)", list(range(1, 17)), default=def_weeks)
cities_sel = st.sidebar.multiselect("Cities", sorted(orders["city"].unique()), default=sorted(orders["city"].unique()))
windows_sel = st.sidebar.multiselect("Window (Night vs Day)", ["Night (00-04)", "Day (04-24)"], default=def_win)
hour_bands_sel = st.sidebar.multiselect(
    "Hour Bands",
    ["00-04 Night", "04-06 Early Morning", "06-22 Day Core", "22-24 Late Evening"],
    default=["00-04 Night", "04-06 Early Morning", "06-22 Day Core", "22-24 Late Evening"],
)
exp_sel = st.sidebar.multiselect("Experiment Group", ["free_delivery", "control"], default=["free_delivery", "control"])

fdf = orders[
    orders["week_num"].isin(weeks_sel)
    & orders["city"].isin(cities_sel)
    & orders["time_window"].isin(windows_sel)
    & orders["hour_band"].isin(hour_bands_sel)
    & orders["experiment_group"].isin(exp_sel)
]

# --- Hero Banner & Clickable Pill Navigation ---
st.markdown(
    """
    <div class="hero-banner">
        <h2>🦉 Zippto Night Owl — Unit Economics & Experiment Intelligence</h2>
        <p>Click any requirement button below (M1–M7 or Bonus) to jump straight to that analysis, SQL, chart, or simulator.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

row1 = st.columns(5)
for idx, tab_name in enumerate(TABS[:5]):
    btn_type = "primary" if st.session_state.active_tab == tab_name else "secondary"
    if row1[idx].button(tab_name, key=f"nav_{idx}", use_container_width=True, type=btn_type):
        st.session_state.active_tab = tab_name
        st.rerun()

row2 = st.columns(4)
for idx, tab_name in enumerate(TABS[5:]):
    btn_type = "primary" if st.session_state.active_tab == tab_name else "secondary"
    if row2[idx].button(tab_name, key=f"nav_{idx+5}", use_container_width=True, type=btn_type):
        st.session_state.active_tab = tab_name
        st.rerun()

st.write("")

# --- 6 KPI Cards ---
n_orders = len(fdf)
gross_gmv = fdf["gmv"].sum()
net_gmv = fdf["net_gmv"].sum()
refund_pct = 100.0 * fdf["refund_amount"].sum() / gross_gmv if gross_gmv > 0 else 0.0
aov = fdf["gmv"].mean() if n_orders else 0.0
on_time_pct = 100.0 * fdf["is_on_time"].mean() if n_orders else 0.0
avg_deliv_min = fdf["delivered_minutes"].mean() if n_orders else 0.0

n_nights = fdf.loc[fdf["since_launch"], "order_date"].nunique() if fdf["since_launch"].any() else 0
n_night_stores = stores[(stores["night_enabled"]) & (stores["city"].isin(cities_sel))].shape[0]
night_store_cost_slice = (
    n_night_stores * n_nights * cs["night_store_cost_per_store_per_night_inr"]
    if ("Night (00-04)" in windows_sel and "00-04 Night" in hour_bands_sel and n_nights > 0)
    else 0.0
)
if len(exp_sel) == 1:
    night_store_cost_slice *= 0.5
total_cm = fdf["var_cm"].sum() - night_store_cost_slice
cm_per_order = total_cm / n_orders if n_orders else 0.0

if n_orders > 0:
    cust_counts = fdf.groupby("customer_id")["order_id"].count()
    repeat_num = int((cust_counts >= 2).sum())
    repeat_den = len(cust_counts)
    repeat_pct = 100.0 * repeat_num / repeat_den
else:
    repeat_num, repeat_den, repeat_pct = 0, 0, 0.0

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Delivered Orders", f"{n_orders:,}", f"{len(cities_sel)} cities")
k2.metric("Net GMV", f"₹{net_gmv/1e6:.2f}M", f"Gross ₹{gross_gmv/1e6:.2f}M")
k3.metric("AOV (GMV)", f"₹{aov:.2f}", f"Refund {refund_pct:.2f}%")
k4.metric("CM / Order", f"₹{cm_per_order:.2f}", f"Total ₹{total_cm/1e3:,.1f}k")
k5.metric("Repeat Rate (≥2)", f"{repeat_pct:.2f}%", f"{repeat_num:,} / {repeat_den:,}")
k6.metric("On-Time %", f"{on_time_pct:.2f}%", f"Avg {avg_deliv_min:.1f} min")

st.divider()
active = st.session_state.active_tab

# --- Tab Views ---
if active == "🏠 Overview":
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            """
            <div class="callout-card callout-red">
                <div class="callout-tag">M2 · Unit Economics Reality</div>
                <div class="callout-title">Night loses ₹21.52 / order (-₹631.5k)</div>
                <div class="callout-body">Vs +₹97.17 daytime CM/order. Fixed store costs (₹2,300/store-night) + ₹58 rider payouts outweigh lower night AOV (₹475 vs ₹575).</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="callout-card callout-amber">
                <div class="callout-tag">M4 · Free-Delivery Experiment</div>
                <div class="callout-title">Novelty Decay: +36.6% → -0.03%</div>
                <div class="callout-body">Waiving the ₹25 fee cut variable CM/user by 31% with zero conversion lift (p=0.38), zero daytime halo (p=0.28), and full decay by Week 16.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """
            <div class="callout-card callout-green">
                <div class="callout-tag">M6 · CFO Recommended Action</div>
                <div class="callout-title">End Fee Waiver · Keep Ben & Mum</div>
                <div class="callout-body">Reinstate ₹25 fee (waived ≥₹499 AOV). Consolidate Hyderabad (-₹52.14/order) & Gurugram (-₹50.65/order) while keeping Bengaluru (-₹1.77).</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")
    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Weekly Trajectory (Filtered Slice)")
        wk_metric = st.selectbox("Select Weekly Metric", ["Orders", "Net GMV (₹)", "AOV (₹)"])
        wk_df = fdf.groupby(["week_num", "time_window"], as_index=False).agg(
            Orders=("order_id", "count"),
            Net_GMV=("net_gmv", "sum"),
            AOV=("gmv", "mean"),
        )
        y_col = {"Orders": "Orders", "Net GMV (₹)": "Net_GMV", "AOV (₹)": "AOV"}[wk_metric]
        fig_wk = px.line(wk_df, x="week_num", y=y_col, color="time_window", markers=True)
        st.plotly_chart(fig_wk, use_container_width=True)
    with g2:
        st.subheader("City Performance Leaderboard (Filtered)")
        city_df = fdf.groupby("city", as_index=False).agg(
            Orders=("order_id", "count"),
            Net_GMV=("net_gmv", "sum"),
            AOV=("gmv", "mean"),
            On_Time_Pct=("is_on_time", lambda s: 100.0 * s.mean()),
        ).sort_values("Net_GMV", ascending=False)
        fig_city = px.bar(city_df, x="city", y="Net_GMV", color="city", text_auto=".2s")
        st.plotly_chart(fig_city, use_container_width=True)

elif active == "✅ M1 Data Quality":
    st.subheader("M1: Data Quality Audit & Deterministic Cleaning Pipeline")
    st.dataframe(audit, use_container_width=True, hide_index=True)
    st.markdown(
        "- **Mixed UTC/IST Timestamps:** `102,224` `legacy_pos` rows stamped in UTC (`...Z`) were converted to `Asia/Kolkata` (+05:30) *before* midnight-window tagging.\n"
        "- **City Spellings:** `102,359` rows standardized (`Bangalore/BLR` → `Bengaluru`, `Bombay/mumbai` → `Mumbai`, `Gurgaon/gurugram` → `Gurugram`, `Hyd/hyderabad` → `Hyderabad`).\n"
        "- **Test Orders:** `917` rows with `is_test = TRUE` removed.\n"
        "- **Duplicates:** `3,685` duplicate `order_id` rows removed (exact + cross-system `app` vs `legacy_pos`).\n"
        "- **Refunds (`-R`):** `10,005` unique refund rows stripped of `-R` and linked to their parent `DELIVERED` order timestamp."
    )

elif active == "✅ M2 Unit Economics":
    st.subheader("M2: Contribution Margin Waterfall by Hour Band & City")
    hb_df = pd.read_csv(DATA_PROC / "unit_economics_by_hour_band.csv")
    cw_df = pd.read_csv(DATA_PROC / "unit_economics_by_city_window.csv")
    c1, c2 = st.columns(2)
    with c1:
        fig_hb = px.bar(hb_df, x="hour_band", y="cm_per_order", color="cm_per_order", color_continuous_scale="RdYlGn", title="CM / Order by Hour Band (Since Launch)", text_auto=".2f")
        st.plotly_chart(fig_hb, use_container_width=True)
    with c2:
        night_cw = cw_df[cw_df["time_window"] == "Night (00-04)"].sort_values("cm_per_order")
        fig_cw = px.bar(night_cw, x="cm_per_order", y="city", orientation="h", title="Night CM / Order by City (Hyderabad Worst at -₹52.14)", text_auto=".2f", color_discrete_sequence=["#dc2626"])
        st.plotly_chart(fig_cw, use_container_width=True)
    st.dataframe(hb_df.round(2), use_container_width=True, hide_index=True)

elif active == "✅ M3 12 Questions":
    st.subheader("M3: The 12 Business Questions (100% DuckDB & Pandas Verified)")
    st.dataframe(q_answers, use_container_width=True, hide_index=True)

elif active == "✅ M4 Experiment":
    st.subheader("M4: Free Delivery Experiment Readout & Novelty Decay")
    st.markdown(
        "**Randomization Validated:** 21,098 `free_delivery` (50.23%) vs 20,902 `control` (49.77%), SRM χ² `p = 0.338`; "
        "pre-launch (Weeks 1–8) AA orders/user balanced (`3.4076` vs `3.4141`, `p = 0.72`)."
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
        fig_lift = px.bar(exp_weekly, x="week_num", y="lift_pct", text_auto=".1f", title="Novelty Decay: Weekly % Lift (+36.6% Wk 9 → -0.03% Wk 16)", color="lift_pct", color_continuous_scale="RdYlGn")
        st.plotly_chart(fig_lift, use_container_width=True)

elif active == "✅ M5 Drill-Down & Sim":
    st.subheader("M5: Store-Level Night Drill-Down & Break-Even Policy Simulator")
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
    sim_var_cm = cs["gross_margin_on_goods"] * (sim_aov - avg_disc) + sim_deliv_fee - avg_rider - cs["packaging_cost_per_order"]
    orders_per_store_night = len(night_base) / (n_st * 56)
    sim_cm = sim_var_cm - (sim_store_cost / orders_per_store_night if orders_per_store_night > 0 else 0)
    be_orders = sim_store_cost / sim_var_cm if sim_var_cm > 0 else np.inf

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Simulated Var. CM / Order", f"₹{sim_var_cm:.2f}")
    m2.metric("Current Orders / Store-Night", f"{orders_per_store_night:.1f}")
    m3.metric("Break-Even Orders / Store-Night", f"{be_orders:.1f}" if np.isfinite(be_orders) else "Unreachable")
    m4.metric("Simulated Net CM / Order", f"₹{sim_cm:.2f}", delta=f"{sim_cm - (-21.52):.2f} vs Baseline")

    st.markdown("#### Store-Level Night Performance (Filtered)")
    store_agg = (
        fdf[fdf["is_night"]]
        .groupby(["store_id", "city"], as_index=False)
        .agg(night_orders=("order_id", "count"), avg_gmv=("gmv", "mean"), var_cm_sum=("var_cm", "sum"))
    )
    if len(store_agg) > 0 and n_nights > 0:
        store_agg["fixed_cost"] = n_nights * cs["night_store_cost_per_store_per_night_inr"] * (0.5 if len(exp_sel) == 1 else 1.0)
        store_agg["cm_per_order"] = (store_agg["var_cm_sum"] - store_agg["fixed_cost"]) / store_agg["night_orders"]
        store_agg["orders_per_night"] = store_agg["night_orders"] / n_nights
        st.dataframe(store_agg.sort_values("cm_per_order").round(2), use_container_width=True, hide_index=True)
    else:
        st.warning("No night orders in current filter selection.")

elif active == "✅ M6 CFO Memo":
    st.subheader("M6: Executive CFO Memorandum (1-Page Decision Brief)")
    st.error("**DECISION: STOP the blanket free-delivery waiver immediately & restructure Night Owl.**")
    st.markdown(
        """
        **1. Night Unit Economics Are Structural Cash Burn (-₹21.52/order vs +₹97.17/order Day):**
        Night AOV is ₹100 lower (`₹475.08` vs `₹575.30`), rider cost is 70% higher (`₹58` vs `₹34`), refund rate is 50% higher (`2.72%` vs `1.81%`), and fixed dark-store overhead (`₹2,300/store-night` = `₹2.06M`) adds `₹70.23/order`. Hyderabad (`-₹52.14/order`) and Gurugram (`-₹50.65/order`) drive 85% of losses.

        **2. Free-Delivery Lift Was Pure Novelty & Cut Variable Margin by 31%:**
        Free delivery lifted overall night orders/user by `+14.85%`, but did not lift conversion (`p=0.377`) or AOV (`p=0.707`), reduced variable CM per assigned user by `-30.96%` (`₹27.82` vs `₹40.30`), and decayed from `+36.6%` in Week 9 to `-0.03%` in Week 16.

        **3. No Daytime Habit Halo Exists to Justify the Subsidy:**
        Refuted by both observational DiD (`p = 0.089`) and causal ITT (`p = 0.275`). With an `85.72%` night repeat rate, core night users will retain under a `₹25` delivery fee (waived only for baskets `>=₹499`), while consolidating Hyderabad & Gurugram night hubs.
        """
    )

elif active == "✅ M7 AI Judgment":
    st.subheader("M7: AI Judgment — Where AI Helped, Verification & Where It Was Wrong")
    st.markdown(
        "- **Where AI Helped:** Accelerated DuckDB SQL schema design, ReportLab PDF layout, Streamlit AppTest harnesses, and statistical test scaffolding.\n"
        "- **How We Verified:** Every metric in the 12 business questions was cross-checked 1-to-1 between pandas (`03_Unit_Economics.ipynb`) and DuckDB SQL (`sql/business_questions.sql`) with automated assertions; all dashboard views were verified via Streamlit `AppTest`.\n"
        "- **Where AI Was Wrong (Caught via Raw Inspection):** Initial AI-generated SQL joined `REFUNDED` rows directly on `order_id = order_id`, returning `0` matches because refund rows carry a `-R` suffix (e.g., `O0306630-R`) and are stamped 6 hours after the parent order. Stripping `-R` and inheriting the parent order's IST timestamp prevented misclassifying night refunds as day refunds."
    )

elif active == "🌟 Bonus: Halo · Forecast · Chat":
    st.subheader("Bonus 1: Daytime Habit Halo Check")
    st.dataframe(halo, use_container_width=True, hide_index=True)

    st.subheader("Bonus 2: 4-Week Night Demand Forecast (Holdout MAPE = 4.41%)")
    weekly_fc = forecast.groupby("week_num", as_index=False)["forecast_night_orders"].sum()
    c1, c2 = st.columns([2, 1])
    with c1:
        st.plotly_chart(px.line(forecast, x="order_date", y="forecast_night_orders", title="28-Day Daily Night Demand Forecast (Weeks 17–20)"), use_container_width=True)
    with c2:
        st.dataframe(weekly_fc.round(1), use_container_width=True, hide_index=True)

    st.subheader("Bonus 3: Ask the Data — Live DuckDB SQL")
    presets = {
        "City Night vs Day Orders & Net GMV": "SELECT city, time_window, COUNT(*) AS orders, ROUND(SUM(net_gmv), 2) AS net_gmv FROM cleaned_orders WHERE since_launch = TRUE GROUP BY 1, 2 ORDER BY 1, 2",
        "Promo Code Usage at Night": "SELECT promo_code, COUNT(*) AS orders, ROUND(AVG(gmv), 2) AS aov, ROUND(AVG(discount), 2) AS avg_disc FROM cleaned_orders WHERE since_launch = TRUE AND is_night = TRUE GROUP BY 1 ORDER BY 2 DESC",
        "Top 10 Night Stores by Volume": "SELECT store_id, city, COUNT(*) AS night_orders, ROUND(AVG(gmv), 2) AS aov FROM cleaned_orders WHERE since_launch = TRUE AND is_night = TRUE GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 10",
    }
    choice = st.selectbox("Quick Question Templates", list(presets.keys()))
    sql_input = st.text_area("DuckDB SQL Query (tables: cleaned_orders, stores, exp)", value=presets[choice], height=100)
    if st.button("Run Query"):
        try:
            con = duckdb.connect()
            con.register("cleaned_orders", orders)
            con.register("stores", stores)
            con.register("exp", exp)
            st.dataframe(con.execute(sql_input).fetchdf(), use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"SQL Error: {exc}")
