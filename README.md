# Zippto Night Owl: Profitability, Experiment & Strategy Analysis

**Author:** Anshu Kumari  
**Competition:** India AI Open — Round 2 (Data Analyst · Gen AI · Build)

## Executive Summary
Zippto launched midnight-to-4 AM IST delivery across 4 cities (Bengaluru, Mumbai, Gurugram, Hyderabad) 8 weeks ago and ran a 42,000-user randomized experiment waiving the ₹25 delivery fee for 50% of users.

- **Night Unit Economics (M2):** Night orders lose **₹21.52 per order** vs **+₹97.17 per order** during the day, driven by lower AOV (₹475.08 vs ₹575.30), higher rider pay (₹58 vs ₹34), higher refund rate (2.72% vs 1.81%), and ₹70.23/order in night dark-store fixed costs (₹2,300/store-night across 16 stores). **Hyderabad (-₹52.14/order)** and **Gurugram (-₹50.65/order)** account for 85% of night losses.
- **Free Delivery Experiment (M4):** Waiving the ₹25 fee lifted night orders/user by +14.85% overall (`0.7467` vs `0.6501`, `p = 1.66e-10`), but did not lift conversion (`p = 0.377`) or AOV (`p = 0.707`), reduced variable CM/assigned user by **-30.96%** (`₹27.82` vs `₹40.30`), and exhibited a textbook **novelty decay** from **+36.6% in Week 9 to -0.03% in Week 16**.
- **Daytime Habit Halo (Bonus):** Refuted by both observational Difference-in-Differences (`p = 0.089`) and causal ITT (`p = 0.275`).
- **Recommendation:** End the blanket free-delivery waiver immediately, reinstate a ₹25 delivery fee (waived only for baskets ≥₹499), and consolidate low-density night dark stores in Hyderabad and Gurugram while retaining Bengaluru (`-₹1.77/order`).

## Repository Structure
```
Zippto-Night-owl/
├── data/
│   ├── raw/                  # Zippto Night Owl v1.1 dataset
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
│   └── app.py                # Interactive Streamlit + DuckDB dashboard
├── reports/
│   ├── cfo_memo.pdf          # 1-page Executive CFO Memo
│   └── business_analysis.pdf # Full M1-M7 + Bonus Report
├── requirements.txt
└── README.md
```

## Quickstart
```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```
