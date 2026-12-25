# 🦉 Zippto Night Owl — Unit Economics & Experiment Intelligence

**Author:** Anshu Kumari  
**Track:** India AI Open · Round 2 · Data Analyst (Gen AI · Build)  
**Links:** [📊 Live Dashboard](https://zippto-night-owl-anshu.streamlit.app/) · [📄 1-Page CFO Memo (PDF)](reports/cfo_memo.pdf) · [📑 Full Business Analysis (PDF)](reports/business_analysis.pdf)

---

## Executive Verdict

> **Decision: Stop the blanket free-delivery waiver immediately and restructure Night Owl.**  
> Reinstate a **₹25 delivery fee** (waived only for baskets **≥ ₹499**), consolidate low-density night dark stores in **Hyderabad (-₹52.14/order)** and **Gurugram (-₹50.65/order)**, and retain **Bengaluru (-₹1.77/order)** as the near-break-even flagship market.

| Pillar | Key Finding | Business Impact |
| :--- | :--- | :--- |
| **M1 · Data Quality** | Cleaned **340,249** raw rows → **316,981** delivered orders (16 weeks) | Fixed `102,224` UTC timestamps, `102,359` city typos, `3,685` dupes, `917` test rows, `10,005` `-R` refunds |
| **M2 · Unit Economics** | Night CM = **-₹21.52/order** vs Day CM = **+₹97.17/order** | Night loses **₹631.5k** over 8 weeks; ₹70.23/order store overhead + ₹58 rider pay |
| **M4 · Experiment & Novelty** | Overall `+14.85%` lift decayed **+36.6% (Wk 9) → -0.03% (Wk 16)** | Cut variable CM/user by **-30.96%** (₹27.82 vs ₹40.30) with zero conversion/AOV lift |
| **Bonus · Daytime Halo** | Observational DiD `p = 0.089` · Causal ITT `p = 0.275` | Refutes the hypothesis that night orders build a daytime ordering habit |
| **Bonus · 4-Wk Forecast** | Ridge time-series model (**4.41% holdout MAPE** on Weeks 15–16) | Forecasts **3,438 → 3,284** weekly night orders across Weeks 17–20 |

---

## M2 · Unit Economics Waterfall (Since Launch)

`Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee`  
`Contribution Margin / Order = Net Revenue − Rider Cost (by Hour) − Packaging (₹7) − Night Store Fixed Cost (₹2,300/store-night ÷ Night Orders)`

| Hour Band | Orders | Avg GMV | Net Revenue | Rider Cost | Packaging | Store Cost | CM / Order |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **00-04 Night** | 29,343 | ₹475.08 | ₹113.71 | ₹58.00 | ₹7.00 | ₹70.23 | **-₹21.52** |
| **04-06 Early Morning** | 2,535 | ₹568.93 | ₹137.54 | ₹42.00 | ₹7.00 | ₹0.00 | **+₹88.54** |
| **06-22 Day Core** | 127,484 | ₹575.46 | ₹139.02 | ₹34.00 | ₹7.00 | ₹0.00 | **+₹98.02** |
| **22-24 Late Evening** | 14,364 | ₹575.00 | ₹138.94 | ₹42.00 | ₹7.00 | ₹0.00 | **+₹89.94** |

![Unit Economics by Hour Band and City](data/processed/chart_unit_economics.png)

---

## M3 · The 12 Business Questions (100% DuckDB & Pandas Verified)

All queries are reproducible in [`sql/business_questions.sql`](sql/business_questions.sql) and [`notebooks/03_Unit_Economics.ipynb`](notebooks/03_Unit_Economics.ipynb).

| Q# | Business Question | Verified Answer |
| :---: | :--- | :--- |
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| **Q2** | Net GMV (GMV − refunds) by city since launch, ranked | **1. Bengaluru** ₹32,123,771.74 · **2. Mumbai** ₹29,164,027.49 · **3. Gurugram** ₹17,017,372.66 · **4. Hyderabad** ₹16,815,852.52 |
| **Q3** | Share of orders since launch that are night orders (%) | **16.89%** (`29,343 / 173,726`) |
| **Q4** | Average order value (GMV) of night vs day orders | **Night:** ₹475.08 · **Day:** ₹575.30 |
| **Q5** | On-time % (delivered within promised minutes) | **Night:** 80.31% · **Day:** 66.58% |
| **Q6** | Contribution margin per order (night vs day) | **Night:** -₹21.52 · **Day:** +₹97.17 |
| **Q7** | City with most negative CM per night order | **Hyderabad** (-₹52.14) |
| **Q8** | Night repeat rate (% with 2+ night orders) | **85.72%** (`7,687 / 8,968` customers) |
| **Q9** | Refund rate (refunded GMV as % of GMV) | **Night:** 2.72% · **Day:** 1.81% |
| **Q10** | Duplicate order rows removed | **3,685** (non-test exact + cross-system) |
| **Q11** | Raw rows stamped in UTC | **102,224** (`legacy_pos`) |
| **Q12** | Experiment: night orders/assigned user & % lift | **free_delivery:** 0.7467 · **control:** 0.6501 · **Lift:** +14.85% |

---

## M4 · Free-Delivery Experiment & Novelty Decay

- **Randomization & Balance:** 21,098 `free_delivery` (50.23%) vs 20,902 `control` (49.77%), SRM χ² `p = 0.338`; pre-launch (Weeks 1–8) AA orders/user balanced (`3.4076` vs `3.4141`, `p = 0.72`).
- **Treatment Effects:** Night conversion (`21.53%` vs `21.18%`, `p = 0.377`) and AOV (`₹475.54` vs `₹474.54`, `p = 0.707`) did not move, while variable CM per assigned user dropped **-30.96%** (`₹27.82` vs `₹40.30`, `p = 5.5e-48`).

![Experiment Novelty Decay](data/processed/chart_experiment_novelty.png)

---

## Bonus · 4-Week Night Demand Forecast

![4-Week Night Demand Forecast](data/processed/chart_forecast.png)

---

## Repository Structure

```text
Zippto-Night-owl/
├── data/
│   ├── raw/                  # Zippto Night Owl v1.1 dataset & cost sheets
│   ├── processed/            # Cleaned parquet, audit CSVs, summary tables & charts
│   └── README.md
├── notebooks/
│   ├── 01_Data_Exploration.ipynb
│   ├── 02_Data_Cleaning.ipynb
│   ├── 03_Unit_Economics.ipynb
│   └── 04_Experiment_Analysis.ipynb
├── sql/
│   ├── data_quality.sql
│   ├── business_questions.sql
│   └── experiment_analysis.sql
├── dashboard/
│   ├── .streamlit/config.toml
│   └── app.py                # Interactive Streamlit + DuckDB dashboard (M1–M7 & Bonus)
├── reports/
│   ├── cfo_memo.pdf          # 1-page Executive CFO Memo
│   └── business_analysis.pdf # Full M1–M7 + Bonus Report
├── requirements.txt
└── README.md
```

## Quickstart

```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```
