"""
End-to-End Analytics Runner for Fashion E-Commerce Returns & RTO Analytics.
1. Ensures data exists (or generates it deterministically)
2. Loads CSVs into SQLite and executes all SQL queries from sql/02_kpi_and_rto_analysis.sql
3. Exports query results to outputs/tables/*.csv
4. Generates publication-ready PNG charts in assets/
5. Exports a formula-driven multi-sheet Excel KPI Report in outputs/
6. Generates an interactive HTML dashboard in dashboard/index.html
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd
import seaborn as sns

from generate_data import generate_fashion_dataset


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SQL_DIR = ROOT / "sql"
OUT_TABLES = ROOT / "outputs" / "tables"
ASSETS_DIR = ROOT / "assets"
DASHBOARD_DIR = ROOT / "dashboard"


def load_into_sqlite(db_path: Path) -> sqlite3.Connection:
    """Create schema and bulk load CSV tables into SQLite."""
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    schema_sql = (SQL_DIR / "01_schema.sql").read_text(encoding="utf-8")
    conn.executescript(schema_sql)

    for table in ("customers", "products", "orders"):
        df = pd.read_csv(DATA_DIR / f"{table}.csv", keep_default_na=False)
        df.to_sql(table, conn, if_exists="append", index=False)

    conn.commit()
    return conn


def split_named_queries(sql_text: str) -> list[tuple[str, str]]:
    """Parse '-- Q1: ...' blocks from SQL file."""
    queries: list[tuple[str, str]] = []
    current_name = None
    current_lines: list[str] = []

    for line in sql_text.splitlines():
        if line.strip().startswith("-- Q"):
            if current_name and current_lines:
                stmt = "\n".join(current_lines).strip()
                if stmt:
                    queries.append((current_name, stmt))
            current_name = line.strip().lstrip("- ").split(":")[0].strip()
            current_lines = []
        elif current_name is not None:
            current_lines.append(line)

    if current_name and current_lines:
        stmt = "\n".join(current_lines).strip()
        if stmt:
            queries.append((current_name, stmt))

    return queries


def execute_sql_suite(conn: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    """Run all analytical SQL queries and save CSV outputs."""
    OUT_TABLES.mkdir(parents=True, exist_ok=True)
    sql_text = (SQL_DIR / "02_kpi_and_rto_analysis.sql").read_text(encoding="utf-8")
    named_queries = split_named_queries(sql_text)

    slug_map = {
        "Q1": "q1_executive_kpis",
        "Q2": "q2_category_performance",
        "Q3": "q3_discount_band_elasticity",
        "Q4": "q4_payment_city_rto_matrix",
        "Q5": "q5_return_reason_breakdown",
        "Q6": "q6_monthly_trends",
        "Q7": "q7_top_return_brands",
    }

    results: dict[str, pd.DataFrame] = {}
    for qid, stmt in named_queries:
        df = pd.read_sql_query(stmt, conn)
        slug = slug_map.get(qid, qid.lower())
        df.to_csv(OUT_TABLES / f"{slug}.csv", index=False)
        results[qid] = df
    return results


def generate_charts(results: dict[str, pd.DataFrame]) -> None:
    """Create 4 clean analytical PNG charts for README & portfolio."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", font_scale=1.0)
    palette_navy = "#1e293b"
    palette_coral = "#e11d48"
    palette_teal = "#0d9488"
    palette_amber = "#d97706"

    # 1. Category Net Revenue vs Return Rate %
    q2 = results["Q2"].sort_values("net_revenue", ascending=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    ax1.barh(q2["category"], q2["net_revenue"] / 1e5, color=palette_teal)
    ax1.set_title("Net Realized Revenue by Category (INR Lakhs)", fontweight="bold")
    ax1.set_xlabel("Net Revenue (INR Lakhs)")
    for i, v in enumerate(q2["net_revenue"] / 1e5):
        ax1.text(v + 0.5, i, f"Rs {v:.1f}L", va="center", fontsize=9)
    ax1.set_xlim(0, (q2["net_revenue"].max() / 1e5) * 1.2)

    q2_ret = results["Q2"].sort_values("return_rate_pct", ascending=True)
    colors = [palette_coral if r >= 20 else palette_navy for r in q2_ret["return_rate_pct"]]
    ax2.barh(q2_ret["category"], q2_ret["return_rate_pct"], color=colors)
    ax2.set_title("Customer Return Rate (%) by Category", fontweight="bold")
    ax2.set_xlabel("Return Rate (%)")
    for i, v in enumerate(q2_ret["return_rate_pct"]):
        ax2.text(v + 0.3, i, f"{v:.1f}%", va="center", fontsize=9)
    ax2.set_xlim(0, q2_ret["return_rate_pct"].max() * 1.2)
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "01_category_revenue_vs_returns.png", dpi=180)
    plt.close()

    # 2. Discount Band Cannibalization (Return Rate vs Net Margin %)
    q3 = results["Q3"].copy()
    fig, ax1 = plt.subplots(figsize=(9, 4.6))
    x = range(len(q3))
    bars = ax1.bar(x, q3["return_rate_pct"], width=0.45, color=palette_coral, alpha=0.88, label="Return Rate (%)")
    ax1.set_ylabel("Return Rate (%)", color=palette_coral, fontweight="bold")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(q3["discount_band"], fontsize=9.5)
    ax1.set_ylim(0, q3["return_rate_pct"].max() * 1.3)
    for b in bars:
        h = b.get_height()
        ax1.text(b.get_x() + b.get_width() / 2, h + 0.5, f"{h:.1f}%", ha="center", fontsize=9)

    ax2 = ax1.twinx()
    ax2.plot(x, q3["net_margin_pct"], color=palette_navy, marker="o", linewidth=2.4, label="Net Margin (%)")
    ax2.set_ylabel("Net Margin (%)", color=palette_navy, fontweight="bold")
    ax2.set_ylim(0, q3["net_margin_pct"].max() * 1.35)
    for idx_pt, m in enumerate(q3["net_margin_pct"]):
        ax2.text(idx_pt, m + 1.2, f"{m:.1f}%", ha="center", color=palette_navy, fontsize=9, fontweight="bold")
    plt.title("Discount Depth vs. Return Rate & Net Margin Cannibalization", fontweight="bold", pad=12)
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "02_discount_cannibalization.png", dpi=180)
    plt.close()

    # 3. Payment Mode x City Tier RTO Heatmap
    q4_piv = results["Q4"].pivot(index="city_tier", columns="payment_channel", values="rto_rate_pct")
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    sns.heatmap(q4_piv, annot=True, fmt=".2f", cmap="YlOrRd", linewidths=0.8, ax=ax, cbar_kws={"label": "RTO Rate (%)"})
    ax.set_title("RTO Rate (%) by City Tier & Payment Channel", fontweight="bold", pad=10)
    ax.set_xlabel("Payment Channel")
    ax.set_ylabel("City Tier")
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "03_rto_city_payment_heatmap.png", dpi=180)
    plt.close()

    # 4. Monthly GMV vs Net Revenue & Seasonal Sale Peaks
    q6 = results["Q6"].copy()
    fig, ax = plt.subplots(figsize=(10.5, 4.5))
    ax.plot(q6["order_month"], q6["gross_gmv"] / 1e5, marker="o", linewidth=2.2, color=palette_amber, label="Gross GMV (Lakhs)")
    ax.plot(q6["order_month"], q6["net_revenue"] / 1e5, marker="s", linewidth=2.2, color=palette_teal, label="Net Realized Revenue (Lakhs)")
    ax.fill_between(q6["order_month"], q6["net_revenue"] / 1e5, q6["gross_gmv"] / 1e5, color=palette_coral, alpha=0.14, label="Return/RTO Leakage")
    ax.set_title("Monthly Gross GMV vs. Net Realized Revenue (EORS & Festive Peaks)", fontweight="bold")
    ax.set_ylabel("Amount (INR Lakhs)")
    ax.tick_params(axis="x", rotation=35)
    ax.legend()
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "04_monthly_gmv_leakage.png", dpi=180)
    plt.close()


def export_excel_report(results: dict[str, pd.DataFrame]) -> Path:
    """Create a multi-sheet executive Excel KPI workbook with native Excel formulas."""
    out_xlsx = ROOT / "outputs" / "Fashion_Returns_KPI_Report.xlsx"
    wb = openpyxl.Workbook()

    header_fill = PatternFill("solid", fgColor="0F172A")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    title_font = Font(color="0F172A", bold=True, size=13)
    bold_font = Font(bold=True)

    # Sheet 1: Executive Summary
    ws1 = wb.active
    ws1.title = "Executive Summary"
    ws1["A1"] = "Fashion E-Commerce Sales, Discount & Return (RTO) KPI Summary"
    ws1["A1"].font = title_font

    q1 = results["Q1"].iloc[0]
    summary_rows = [
        ("Metric", "Value", "Business Notes"),
        ("Total Orders Placed", int(q1["total_orders"]), "All placed orders including cancellations"),
        ("Total Shipped Orders", int(q1["shipped_orders"]), "Orders dispatched (excluding pre-ship cancellations)"),
        ("Delivered Orders", int(q1["delivered_orders"]), "Successfully fulfilled and retained orders"),
        ("Customer Returned Orders", int(q1["returned_orders"]), "Post-delivery returns (size, quality, style)"),
        ("RTO Orders (Courier Return)", int(q1["rto_orders"]), "Undelivered / COD refused orders"),
        ("Gross GMV (INR)", float(q1["gross_gmv"]), "Total shipped order value"),
        ("Net Realized Revenue (INR)", float(q1["net_realized_revenue"]), "Revenue retained after returns & RTO"),
        ("GMV Leakage (INR)", "=B8-B9", "Formula: Gross GMV - Net Realized Revenue"),
        ("Average Order Value (INR)", "=B8/B3", "Formula: Gross GMV / Shipped Orders"),
        ("Customer Return Rate (%)", "=B5/(B4+B5)", "Formula: Returned / (Delivered + Returned)"),
        ("RTO Rate (%)", "=B6/B3", "Formula: RTO Orders / Shipped Orders"),
        ("Reverse Logistics Cost (INR)", float(q1["total_reverse_logistics_loss"]), "Direct two-way shipping loss on Returns & RTO"),
        ("Net Contribution Margin (INR)", float(q1["total_net_margin"]), "Net Revenue - COGS - Forward & Reverse Shipping"),
        ("Net Margin (%)", "=B15/B9", "Formula: Net Contribution Margin / Net Revenue"),
    ]
    for r_idx, row in enumerate(summary_rows, start=3):
        for c_idx, val in enumerate(row, start=1):
            cell = ws1.cell(row=r_idx, column=c_idx, value=val)
            if r_idx == 3:
                cell.fill = header_fill
                cell.font = header_font
            elif c_idx == 1:
                cell.font = bold_font

    for r in (8, 9, 10, 11, 14, 15):
        ws1.cell(row=r, column=2).number_format = "#,##0.00"
    for r in (12, 13, 16):
        ws1.cell(row=r, column=2).number_format = "0.00%"
    ws1.freeze_panes = "A4"

    # Additional structured data sheets
    sheet_map = [
        ("Category Performance", results["Q2"]),
        ("Discount Elasticity", results["Q3"]),
        ("RTO City x Payment", results["Q4"]),
        ("Return Reasons", results["Q5"]),
        ("Monthly Trends", results["Q6"]),
        ("Top Return Brands", results["Q7"]),
    ]

    for title, df in sheet_map:
        ws = wb.create_sheet(title=title)
        for c_idx, col_name in enumerate(df.columns, start=1):
            cell = ws.cell(row=1, column=c_idx, value=col_name)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")

        for r_idx, row in enumerate(df.itertuples(index=False), start=2):
            for c_idx, val in enumerate(row, start=1):
                ws.cell(row=r_idx, column=c_idx, value=val)
        ws.freeze_panes = "A2"

    for ws in wb.worksheets:
        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 42)

    wb.save(out_xlsx)
    return out_xlsx


def build_interactive_dashboard(results: dict[str, pd.DataFrame]) -> Path:
    """Write a standalone Chart.js interactive executive BI dashboard HTML."""
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    q1 = results["Q1"].iloc[0].to_dict()
    payload = {
        "kpis": q1,
        "categories": results["Q2"].to_dict(orient="records"),
        "discounts": results["Q3"].to_dict(orient="records"),
        "rto_matrix": results["Q4"].to_dict(orient="records"),
        "reasons": results["Q5"].to_dict(orient="records"),
        "monthly": results["Q6"].to_dict(orient="records"),
    }

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Fashion E-Commerce Returns & RTO Executive Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
  .topbar {{ background: #0f172a; color: #fff; padding: 18px 28px; display: flex; justify-content: space-between; align-items: center; }}
  .topbar h1 {{ margin: 0; font-size: 1.25rem; }}
  .topbar span {{ font-size: 0.85rem; color: #94a3b8; }}
  .container {{ max-width: 1240px; margin: 24px auto; padding: 0 20px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 16px; margin-bottom: 24px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 16px 18px; box-shadow: 0 1px 2px rgba(15,23,42,0.04); }}
  .kpi-label {{ font-size: 0.78rem; text-transform: uppercase; color: #64748b; font-weight: 700; letter-spacing: 0.04em; }}
  .kpi-val {{ font-size: 1.55rem; font-weight: 800; margin-top: 6px; color: #0f172a; }}
  .kpi-sub {{ font-size: 0.8rem; color: #475569; margin-top: 4px; }}
  .chart-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 20px; }}
  .card h3 {{ margin: 0 0 12px 0; font-size: 1rem; color: #1e293b; }}
</style>
</head>
<body>
<div class="topbar">
  <h1>Myntra-Domain Fashion Retail — Returns, Discount & RTO Analytics</h1>
  <span>15,000 Orders | SQL + Python + BI</span>
</div>
<div class="container">
  <div class="kpi-grid" id="kpis"></div>
  <div class="chart-grid">
    <div class="card"><h3>Category Net Revenue vs. Return Rate (%)</h3><canvas id="catChart"></canvas></div>
    <div class="card"><h3>Discount Band vs. Return Rate & Net Margin (%)</h3><canvas id="discChart"></canvas></div>
    <div class="card"><h3>Monthly Gross GMV vs. Net Realized Revenue</h3><canvas id="monthChart"></canvas></div>
    <div class="card"><h3>Return & RTO Root Causes</h3><canvas id="reasonChart"></canvas></div>
  </div>
</div>
<script>
const DATA = {json.dumps(payload)};
const k = DATA.kpis;
const kpiCards = [
  ["Gross GMV", "Rs " + (k.gross_gmv/1e5).toFixed(2) + " L", k.shipped_orders + " shipped orders"],
  ["Net Realized Revenue", "Rs " + (k.net_realized_revenue/1e5).toFixed(2) + " L", "Leakage: Rs " + (k.return_and_rto_gmv_leakage/1e5).toFixed(2) + " L"],
  ["Customer Return Rate", k.customer_return_rate_pct + "%", k.returned_orders + " returned orders"],
  ["RTO Rate", k.rto_rate_pct + "%", "Reverse Cost: Rs " + (k.total_reverse_logistics_loss/1e5).toFixed(2) + " L"],
  ["Net Contribution Margin", k.net_margin_pct + "%", "Rs " + (k.total_net_margin/1e5).toFixed(2) + " L total"]
];
document.getElementById("kpis").innerHTML = kpiCards.map(c => `<div class="card"><div class="kpi-label">${{c[0]}}</div><div class="kpi-val">${{c[1]}}</div><div class="kpi-sub">${{c[2]}}</div></div>`).join("");

new Chart(document.getElementById("catChart"), {{
  type: "bar",
  data: {{
    labels: DATA.categories.map(d => d.category),
    datasets: [
      {{ label: "Net Revenue (Lakhs)", data: DATA.categories.map(d => +(d.net_revenue/1e5).toFixed(2)), backgroundColor: "#0d9488", yAxisID: "y" }},
      {{ label: "Return Rate (%)", data: DATA.categories.map(d => d.return_rate_pct), type: "line", borderColor: "#e11d48", backgroundColor: "#e11d48", yAxisID: "y1" }}
    ]
  }},
  options: {{ scales: {{ y: {{ position: "left" }}, y1: {{ position: "right", grid: {{ drawOnChartArea: false }} }} }} }}
}});

new Chart(document.getElementById("discChart"), {{
  type: "bar",
  data: {{
    labels: DATA.discounts.map(d => d.discount_band),
    datasets: [
      {{ label: "Return Rate (%)", data: DATA.discounts.map(d => d.return_rate_pct), backgroundColor: "#e11d48" }},
      {{ label: "Net Margin (%)", data: DATA.discounts.map(d => d.net_margin_pct), backgroundColor: "#1e293b" }}
    ]
  }}
}});

new Chart(document.getElementById("monthChart"), {{
  type: "line",
  data: {{
    labels: DATA.monthly.map(d => d.order_month),
    datasets: [
      {{ label: "Gross GMV (Lakhs)", data: DATA.monthly.map(d => +(d.gross_gmv/1e5).toFixed(2)), borderColor: "#d97706", tension: 0.25 }},
      {{ label: "Net Revenue (Lakhs)", data: DATA.monthly.map(d => +(d.net_revenue/1e5).toFixed(2)), borderColor: "#0d9488", tension: 0.25 }}
    ]
  }}
}});

new Chart(document.getElementById("reasonChart"), {{
  type: "doughnut",
  data: {{
    labels: DATA.reasons.map(d => d.return_reason),
    datasets: [{{ data: DATA.reasons.map(d => d.incident_count), backgroundColor: ["#e11d48", "#d97706", "#0284c7", "#64748b"] }}]
  }}
}});
</script>
</body>
</html>"""
    out_html = DASHBOARD_DIR / "index.html"
    out_html.write_text(html, encoding="utf-8")
    return out_html


def main() -> None:
    if not (DATA_DIR / "orders.csv").exists():
        generate_fashion_dataset(DATA_DIR)

    db_path = DATA_DIR / "fashion_retail.db"
    conn = load_into_sqlite(db_path)
    try:
        results = execute_sql_suite(conn)
    finally:
        conn.close()

    generate_charts(results)
    xlsx_path = export_excel_report(results)
    html_path = build_interactive_dashboard(results)

    print("=== Q1 EXECUTIVE KPIs ===")
    print(results["Q1"].to_string(index=False))
    print("\n=== Q2 CATEGORY PERFORMANCE ===")
    print(results["Q2"].to_string(index=False))
    print("\n=== Q3 DISCOUNT ELASTICITY ===")
    print(results["Q3"].to_string(index=False))
    print("\n=== Q4 RTO MATRIX ===")
    print(results["Q4"].to_string(index=False))
    print("\n=== Q5 RETURN REASONS ===")
    print(results["Q5"].to_string(index=False))
    print(f"\nSaved Excel: {xlsx_path}")
    print(f"Saved Interactive Dashboard: {html_path}")


if __name__ == "__main__":
    main()
