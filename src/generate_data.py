"""
Deterministic Fashion E-Commerce Dataset Generator (Myntra-Domain Simulation).
Generates 15,000 realistic fashion retail orders across categories, brands,
city tiers, discount bands, and payment modes with realistic return/RTO dynamics.
"""

from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path
import numpy as np


CATEGORIES = {
    "Women Western Wear": {
        "weight": 0.24,
        "mrp_range": (999, 3999),
        "cogs_ratio": 0.44,
        "base_return_prob": 0.21,
        "size_issue_share": 0.68,
        "brands": ["Vero Moda", "Tokyo Talkies", "Mango", "SASSAFRAS"],
        "sizes": ["XS", "S", "M", "L", "XL"],
    },
    "Men Casual Wear": {
        "weight": 0.22,
        "mrp_range": (799, 3499),
        "cogs_ratio": 0.46,
        "base_return_prob": 0.14,
        "size_issue_share": 0.58,
        "brands": ["Roadster", "HRX", "WROGN", "Highlander"],
        "sizes": ["S", "M", "L", "XL", "XXL"],
    },
    "Ethnic Wear": {
        "weight": 0.18,
        "mrp_range": (1299, 5999),
        "cogs_ratio": 0.41,
        "base_return_prob": 0.19,
        "size_issue_share": 0.62,
        "brands": ["Anouk", "Libas", "Biba", "W"],
        "sizes": ["XS", "S", "M", "L", "XL"],
    },
    "Footwear": {
        "weight": 0.16,
        "mrp_range": (1499, 6499),
        "cogs_ratio": 0.48,
        "base_return_prob": 0.23,
        "size_issue_share": 0.74,
        "brands": ["Puma", "Nike", "Campus", "Red Tape"],
        "sizes": ["UK6", "UK7", "UK8", "UK9", "UK10"],
    },
    "Activewear": {
        "weight": 0.11,
        "mrp_range": (899, 2999),
        "cogs_ratio": 0.45,
        "base_return_prob": 0.12,
        "size_issue_share": 0.55,
        "brands": ["HRX", "Puma", "Cultsport", "Domyos"],
        "sizes": ["S", "M", "L", "XL"],
    },
    "Accessories & Beauty": {
        "weight": 0.09,
        "mrp_range": (499, 2499),
        "cogs_ratio": 0.38,
        "base_return_prob": 0.05,
        "size_issue_share": 0.10,
        "brands": ["Fastrack", "Carlton London", "Lakme", "Maybelline"],
        "sizes": ["Free Size"],
    },
}

CITY_TIERS = ["Tier 1", "Tier 2", "Tier 3"]
CITY_WEIGHTS = [0.46, 0.34, 0.20]

PAYMENT_MODES = ["UPI", "Card", "COD", "Wallet"]


def generate_fashion_dataset(
    output_dir: Path,
    n_orders: int = 15000,
    n_customers: int = 4200,
    seed: int = 42,
) -> dict[str, Path]:
    """Generate customers.csv, products.csv, and orders.csv."""
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Customers
    customers = []
    customer_tiers = rng.choice(CITY_TIERS, size=n_customers, p=CITY_WEIGHTS)
    start_signup = date(2024, 10, 1)
    for cid in range(1, n_customers + 1):
        signup_dt = start_signup + timedelta(days=int(rng.integers(0, 365)))
        customers.append(
            {
                "customer_id": f"CUST_{cid:05d}",
                "city_tier": str(customer_tiers[cid - 1]),
                "is_insider_member": int(rng.random() < 0.32),
                "signup_date": signup_dt.isoformat(),
            }
        )

    # 2. Products
    products = []
    pid = 1
    cat_names = list(CATEGORIES.keys())
    cat_products: dict[str, list[dict]] = {c: [] for c in cat_names}
    for cat in cat_names:
        meta = CATEGORIES[cat]
        for brand in meta["brands"]:
            for _ in range(12):  # 12 SKUs per brand
                mrp = int(rng.integers(meta["mrp_range"][0], meta["mrp_range"][1] + 1) // 50 * 50 + 49)
                cogs = round(mrp * meta["cogs_ratio"] * float(rng.uniform(0.92, 1.08)), 2)
                prod = {
                    "product_id": f"SKU_{pid:04d}",
                    "category": cat,
                    "brand": brand,
                    "mrp": mrp,
                    "unit_cogs": cogs,
                }
                products.append(prod)
                cat_products[cat].append(prod)
                pid += 1

    # 3. Orders across 12 months (2025-01-01 to 2025-12-31)
    cat_weights = [CATEGORIES[c]["weight"] for c in cat_names]
    order_start = date(2025, 1, 1)

    # Seasonal spike weights (Oct/Nov festive sale + Jun/Jul End of Reason Sale)
    day_offsets = np.arange(365)
    day_probs = np.ones(365, dtype=float)
    for d in day_offsets:
        dt = order_start + timedelta(days=int(d))
        if dt.month in (6, 7):  # EORS
            day_probs[d] = 1.45
        elif dt.month in (10, 11):  # Festive Big Fashion Festival
            day_probs[d] = 1.75
        elif dt.month in (2, 3):
            day_probs[d] = 0.85
    day_probs /= day_probs.sum()

    orders = []
    chosen_days = rng.choice(day_offsets, size=n_orders, p=day_probs)
    chosen_cust_idx = rng.integers(0, n_customers, size=n_orders)
    chosen_cats = rng.choice(cat_names, size=n_orders, p=cat_weights)

    for idx in range(n_orders):
        oid = f"ORD_{idx + 1:06d}"
        dt = order_start + timedelta(days=int(chosen_days[idx]))
        cust = customers[int(chosen_cust_idx[idx])]
        cat = str(chosen_cats[idx])
        meta = CATEGORIES[cat]
        prod = cat_products[cat][int(rng.integers(0, len(cat_products[cat])))]
        size = str(rng.choice(meta["sizes"]))
        qty = int(rng.choice([1, 2, 3], p=[0.84, 0.13, 0.03]))

        # Payment mode depends on city tier
        if cust["city_tier"] == "Tier 1":
            pay_probs = [0.48, 0.25, 0.17, 0.10]
        elif cust["city_tier"] == "Tier 2":
            pay_probs = [0.38, 0.14, 0.39, 0.09]
        else:
            pay_probs = [0.28, 0.08, 0.57, 0.07]
        payment_mode = str(rng.choice(PAYMENT_MODES, p=pay_probs))

        # Discount % higher during Jun/Jul & Oct/Nov sales
        if dt.month in (6, 7, 10, 11):
            disc_pct = int(rng.choice([10, 20, 30, 40, 50, 55], p=[0.10, 0.18, 0.26, 0.24, 0.15, 0.07]))
        else:
            disc_pct = int(rng.choice([0, 10, 20, 30, 40, 50], p=[0.18, 0.24, 0.26, 0.18, 0.10, 0.04]))

        mrp_total = round(prod["mrp"] * qty, 2)
        selling_price = round(mrp_total * (1.0 - disc_pct / 100.0), 2)
        cogs_total = round(prod["unit_cogs"] * qty, 2)
        forward_shipping = 55.0 if cust["city_tier"] == "Tier 1" else (72.0 if cust["city_tier"] == "Tier 2" else 95.0)

        # Realistic cancellation, RTO, and customer return probabilities
        cancel_prob = 0.045
        if rng.random() < cancel_prob:
            status = "Cancelled"
            return_reason = "Order Cancelled"
            reverse_logistics_cost = 0.0
            net_revenue = 0.0
            net_margin = 0.0
        else:
            # COD RTO risk (especially Tier 2/3)
            rto_prob = 0.015
            if payment_mode == "COD":
                rto_prob = 0.09 if cust["city_tier"] == "Tier 1" else (0.14 if cust["city_tier"] == "Tier 2" else 0.21)

            if rng.random() < rto_prob:
                status = "RTO"
                return_reason = "COD Undelivered / Refused"
                reverse_logistics_cost = round(forward_shipping * 1.4, 2)
                net_revenue = 0.0
                net_margin = round(-reverse_logistics_cost, 2)
            else:
                # Delivered -> chance of customer return
                ret_prob = meta["base_return_prob"]
                if disc_pct >= 40:
                    ret_prob += 0.055  # impulse buying under deep discounting
                if payment_mode == "COD":
                    ret_prob += 0.030
                if cust["is_insider_member"] == 1:
                    ret_prob -= 0.020

                if rng.random() < min(max(ret_prob, 0.02), 0.55):
                    status = "Returned"
                    r_val = rng.random()
                    if r_val < meta["size_issue_share"]:
                        return_reason = "Size/Fit Issue"
                    elif r_val < meta["size_issue_share"] + 0.20:
                        return_reason = "Quality/Fabric Mismatch"
                    else:
                        return_reason = "Style/Color Expectation"
                    reverse_logistics_cost = round(forward_shipping * 1.65, 2)
                    net_revenue = 0.0
                    net_margin = round(-reverse_logistics_cost, 2)
                else:
                    status = "Delivered"
                    return_reason = "No Return"
                    reverse_logistics_cost = 0.0
                    net_revenue = selling_price
                    net_margin = round(selling_price - cogs_total - forward_shipping, 2)

        orders.append(
            {
                "order_id": oid,
                "order_date": dt.isoformat(),
                "customer_id": cust["customer_id"],
                "product_id": prod["product_id"],
                "size": size,
                "quantity": qty,
                "mrp_total": mrp_total,
                "discount_pct": disc_pct,
                "selling_price": selling_price,
                "cogs_total": cogs_total,
                "forward_shipping_cost": forward_shipping,
                "reverse_logistics_cost": reverse_logistics_cost,
                "payment_mode": payment_mode,
                "order_status": status,
                "return_reason": return_reason,
                "net_revenue": net_revenue,
                "net_margin": net_margin,
            }
        )

    files = {
        "customers": output_dir / "customers.csv",
        "products": output_dir / "products.csv",
        "orders": output_dir / "orders.csv",
    }

    for key, rows in [("customers", customers), ("products", products), ("orders", orders)]:
        with files[key].open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    return files


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "data"
    generated = generate_fashion_dataset(out)
    print(f"Generated dataset in {out}: {[p.name for p in generated.values()]}")
