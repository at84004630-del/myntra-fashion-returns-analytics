# Fashion E-Commerce Sales, Discount & Return Rate (RTO) Analytics

**Tech Stack:** SQL (SQLite / PostgreSQL CTEs & Window Functions) • Python (Pandas, NumPy, Matplotlib, Seaborn, OpenPyXL) • Power BI (DAX) • Excel KPI Reporting

An end-to-end retail analytics project analyzing **15,000 online fashion orders** (`14,280` shipped) to answer three practical business questions:
1. **Which categories and brands lose the most money to returns?**
2. **Do heavy discounts (>40% off) actually hurt profit margin due to higher returns?**
3. **Where do Cash-on-Delivery (COD) shipments fail most before delivery (RTO)?**

---

## Executive KPI Snapshot

| Metric | Value | Business Context |
| :--- | :---: | :--- |
| **Gross GMV (Shipped)** | **₹3,58,25,399** | 14,280 shipped orders (AOV: ₹2,508.78) |
| **Net Realized Revenue** | **₹2,70,69,519** | **₹87.56 Lakhs** lost to Returns & RTO |
| **Customer Return Rate** | **18.63%** | 2,503 post-delivery customer returns |
| **RTO Rate (Courier Return)** | **5.91%** | 844 undelivered / refused shipments |
| **Reverse Logistics Cost** | **₹3,76,961** | Direct two-way shipping loss |
| **Net Contribution Margin** | **36.49%** | ₹98,77,323 after COGS & logistics |

---

## Key Analytical Findings & Recommendations

### 1. Category Return Risk & Size-Fit Bottleneck
![Category Revenue vs Returns](assets/01_category_revenue_vs_returns.png)
- **Footwear (25.08%)** and **Women Western Wear (22.80%)** carry the highest return rates, whereas **Accessories & Beauty (5.51%)** has minimal return risk.
- **Size/Fit Issue** drives **46.52%** of all failed orders (`1,557` incidents; `₹41.99 Lakhs` GMV lost). Brands like **Nike (28.43%, 73.5% size-related)**, **Red Tape (26.56%, 76.5% size-related)**, and **SASSAFRAS (24.91%, 73.0% size-related)** are top targets for dynamic size-chart calibration.

### 2. Deep Discounting (>40% Off) Cannibalizes Margin
![Discount Cannibalization](assets/02_discount_cannibalization.png)
- Orders with **0–10% discount** yield a **49.39% net margin** and **16.78% return rate**.
- Orders with **>40% discount** spike to a **23.16% return rate** and collapse net margin to just **2.28%**.
- **Recommendation:** Cap deep-discount tiers on high-return Footwear/Western Wear SKUs and shift promotional budgets toward bundled cart-threshold offers.

### 3. Tier 3 COD Drives 23.5x Higher RTO Than Prepaid
![RTO Heatmap](assets/03_rto_city_payment_heatmap.png)
- **Tier 3 COD** suffers a **21.13% RTO rate** (`₹47,348` direct reverse logistics loss), compared to **0.90%** on **Tier 3 Prepaid (UPI/Card/Wallet)**.
- **Recommendation:** Introduce a `₹49` COD verification fee or instant UPI discount nudge on high-risk Tier 2/3 pin codes.

### 4. Seasonal Sale GMV vs. Leakage (EORS & Festive Peaks)
![Monthly GMV Leakage](assets/04_monthly_gmv_leakage.png)

---

## Repository Structure

```text
├── assets/                          # Publication-ready analytical charts (PNG)
├── dashboard/index.html             # Interactive Chart.js Executive BI Dashboard
├── data/                            # Generated relational CSVs (customers, products, orders)
├── outputs/
│   ├── Fashion_Returns_KPI_Report.xlsx  # Multi-sheet Excel workbook with live formulas
│   └── tables/                      # Exported CSV results for Q1–Q7 SQL queries
├── powerbi/dax_measures.md          # Star schema model & DAX KPI formulas
├── sql/
│   ├── 01_schema.sql                # Normalized DDL + indexes
│   └── 02_kpi_and_rto_analysis.sql  # 7 analytical queries (CTEs, DENSE_RANK, LAG, SUM OVER)
├── src/
│   ├── generate_data.py             # Deterministic fashion retail simulator (seed=42)
│   └── run_analysis.py              # End-to-end SQLite + Excel + Chart + Dashboard runner
└── tests/test_analytics.py          # Pytest data & SQL validation suite
```

## How to Run Locally

```bash
pip install -r requirements.txt
python src/run_analysis.py
pytest -v
```
