"""Synthetic demonstration T-shirt e-commerce sales dataset generator.

NOTE: All generated records are strictly synthetic demonstration data created
for analytics and K-Means machine learning evaluation. They do NOT represent
actual sales figures from any named brand.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

BRAND_SPECS: Dict[str, Dict] = {
    "Nike": {"price_range": (1399, 3299), "cost_ratio": (0.44, 0.56), "weight": 0.145, "return_bias": 0.055},
    "Adidas": {"price_range": (1299, 2999), "cost_ratio": (0.46, 0.58), "weight": 0.132, "return_bias": 0.060},
    "Puma": {"price_range": (999, 2299), "cost_ratio": (0.48, 0.60), "weight": 0.112, "return_bias": 0.072},
    "Zara": {"price_range": (1290, 2990), "cost_ratio": (0.43, 0.55), "weight": 0.095, "return_bias": 0.105},
    "Levi's": {"price_range": (1099, 2499), "cost_ratio": (0.46, 0.58), "weight": 0.100, "return_bias": 0.065},
    "H&M": {"price_range": (699, 1799), "cost_ratio": (0.50, 0.64), "weight": 0.102, "return_bias": 0.098},
    "Uniqlo": {"price_range": (990, 1990), "cost_ratio": (0.45, 0.56), "weight": 0.088, "return_bias": 0.050},
    "US Polo Assn": {"price_range": (1199, 2599), "cost_ratio": (0.45, 0.57), "weight": 0.090, "return_bias": 0.062},
    "Roadster": {"price_range": (499, 1199), "cost_ratio": (0.58, 0.72), "weight": 0.074, "return_bias": 0.115},
    "HRX": {"price_range": (499, 1299), "cost_ratio": (0.57, 0.71), "weight": 0.062, "return_bias": 0.095},
}

CATEGORIES = ["Oversized", "Regular Fit", "Slim Fit", "Polo", "Graphic", "Printed", "Plain"]
CATEGORY_WEIGHTS = [0.21, 0.22, 0.13, 0.13, 0.12, 0.10, 0.09]
CATEGORY_PRICE_MULT = {
    "Oversized": 1.12,
    "Regular Fit": 0.94,
    "Slim Fit": 1.00,
    "Polo": 1.26,
    "Graphic": 1.08,
    "Printed": 0.98,
    "Plain": 0.85,
}

COLOURS = ["Black", "White", "Navy Blue", "Olive Green", "Charcoal", "Beige", "Maroon", "Sky Blue", "Sage Green", "Mustard"]
COLOUR_WEIGHTS = [0.23, 0.18, 0.14, 0.10, 0.09, 0.07, 0.06, 0.05, 0.04, 0.04]

SIZES = ["XS", "S", "M", "L", "XL", "XXL"]
SIZE_WEIGHTS = [0.05, 0.16, 0.28, 0.27, 0.17, 0.07]

CITY_STATES: List[Tuple[str, str, float]] = [
    ("Mumbai", "Maharashtra", 0.13),
    ("Pune", "Maharashtra", 0.07),
    ("Bengaluru", "Karnataka", 0.12),
    ("Mysuru", "Karnataka", 0.02),
    ("New Delhi", "Delhi", 0.10),
    ("Hyderabad", "Telangana", 0.08),
    ("Chennai", "Tamil Nadu", 0.06),
    ("Coimbatore", "Tamil Nadu", 0.02),
    ("Kolkata", "West Bengal", 0.06),
    ("Ahmedabad", "Gujarat", 0.05),
    ("Surat", "Gujarat", 0.025),
    ("Gurugram", "Haryana", 0.05),
    ("Noida", "Uttar Pradesh", 0.045),
    ("Lucknow", "Uttar Pradesh", 0.03),
    ("Jaipur", "Rajasthan", 0.035),
    ("Kochi", "Kerala", 0.03),
    ("Indore", "Madhya Pradesh", 0.025),
    ("Chandigarh", "Chandigarh", 0.025),
    ("Nagpur", "Maharashtra", 0.015),
    ("Bhubaneswar", "Odisha", 0.01),
]

PAYMENT_METHODS = ["UPI", "Credit Card", "Debit Card", "Cash on Delivery", "Net Banking", "Wallet"]
PAYMENT_WEIGHTS = [0.46, 0.19, 0.13, 0.12, 0.06, 0.04]

PLATFORMS = ["Myntra", "Amazon India", "Flipkart", "Ajio", "Brand Official Store", "Tata CLiQ"]
PLATFORM_WEIGHTS = [0.28, 0.25, 0.17, 0.12, 0.11, 0.07]

STYLE_WORDS = {
    "Oversized": ["Drop-Shoulder", "Boxy Heavyweight", "Relaxed Street", "Structured Boxy"],
    "Regular Fit": ["Essential Crew", "Everyday Cotton", "Classic Jersey", "Core Soft"],
    "Slim Fit": ["Athletic Tapered", "Contoured Stretch", "Tailored Crew", "Active Slim"],
    "Polo": ["Pique Classic", "Collar Knit", "Performance Polo", "Tipped Collar"],
    "Graphic": ["Typography Print", "Minimal Crest", "Urban Vector", "Retro Emblem"],
    "Printed": ["All-Over Print", "Micro Pattern", "Botanical Motif", "Abstract Stripe"],
    "Plain": ["Solid Supima", "Pure Combed", "Heavy Cotton Blank", "Essential Solid"],
}


def _build_product_catalog(rng: np.random.Generator) -> List[Dict]:
    catalog: List[Dict] = []
    idx = 1
    for brand, spec in BRAND_SPECS.items():
        prefix = "".join(ch for ch in brand.upper() if ch.isalnum())[:3].ljust(3, "X")
        low_p, high_p = spec["price_range"]
        low_c, high_c = spec["cost_ratio"]
        # 14 SKUs per brand = 140 realistic synthetic products
        for j in range(14):
            cat = CATEGORIES[j % len(CATEGORIES)]
            style = STYLE_WORDS[cat][(j // len(CATEGORIES) + idx) % len(STYLE_WORDS[cat])]
            base_price = rng.uniform(low_p, high_p) * CATEGORY_PRICE_MULT[cat]
            unit_price = round(base_price / 10) * 10 - 1  # Indian retail ending like 1299, 1499
            unit_price = max(399.0, float(unit_price))

            # Intentionally create realistic business-insight patterns:
            # 1) A few high-volume low-margin SKUs
            cost_ratio = rng.uniform(low_c, high_c)
            if j == 1 and brand in ("Roadster", "HRX", "H&M"):
                cost_ratio = 0.84  # thin margin hero item
            unit_cost = round(unit_price * cost_ratio, 2)

            # 2) A couple of high-return SKUs (e.g. sizing issues on Zara Oversized / Roadster Printed)
            return_rate_mult = 1.0
            if (brand == "Zara" and cat == "Oversized" and j == 0) or (brand == "Roadster" and cat == "Printed" and j == 5):
                return_rate_mult = 3.1

            catalog.append(
                {
                    "product_id": f"{prefix}-TS-{idx:03d}",
                    "product_name": f"{brand} {style} {cat} Tee",
                    "brand_name": brand,
                    "tshirt_category": cat,
                    "unit_price": unit_price,
                    "unit_cost": unit_cost,
                    "return_rate_mult": return_rate_mult,
                    "popularity": float(rng.lognormal(mean=0.0, sigma=0.55)),
                }
            )
            idx += 1
    return catalog


def generate_synthetic_sales_df(
    n_customers: int = 2400,
    target_rows: int = 18500,
    seed: int = 42,
    start_date: date = date(2025, 1, 1),
    end_date: date = date(2026, 12, 28),
) -> pd.DataFrame:
    """Generate a realistic synthetic Indian T-shirt e-commerce sales DataFrame.

    Customer archetypes are used solely to generate realistic RFM distributions
    (recency, frequency, spend) so K-Means clustering can uncover natural segments;
    no archetype label is ever stored in the exported dataset.
    """
    rng = np.random.default_rng(seed)
    catalog = _build_product_catalog(rng)
    catalog_by_brand: Dict[str, List[Dict]] = {}
    for p in catalog:
        catalog_by_brand.setdefault(p["brand_name"], []).append(p)

    brands = list(BRAND_SPECS.keys())
    brand_weights = np.array([BRAND_SPECS[b]["weight"] for b in brands])
    brand_weights = brand_weights / brand_weights.sum()

    city_names = [c[0] for c in CITY_STATES]
    state_map = {c[0]: c[1] for c in CITY_STATES}
    city_weights = np.array([c[2] for c in CITY_STATES])
    city_weights = city_weights / city_weights.sum()

    total_days = (end_date - start_date).days

    # Six latent behavioural propensities (NOT written to output!)
    archetypes = np.array(["premium", "loyal", "regular", "budget", "at_risk", "recent"])
    arch_probs = np.array([0.09, 0.17, 0.25, 0.19, 0.18, 0.12])
    cust_arch = rng.choice(archetypes, size=n_customers, p=arch_probs)

    cust_ids = [f"CUST-{i + 1:05d}" for i in range(n_customers)]
    cust_cities = rng.choice(city_names, size=n_customers, p=city_weights)
    cust_ages = np.clip(rng.normal(28.5, 7.2, size=n_customers).round().astype(int), 18, 62)

    # Order count weights per archetype scaled cleanly to hit target_rows
    base_orders = {
        "premium": (11, 20),
        "loyal": (7, 13),
        "regular": (4, 7),
        "budget": (2, 5),
        "at_risk": (2, 6),
        "recent": (1, 2),
    }
    raw_order_counts = np.array(
        [int(rng.integers(base_orders[a][0], base_orders[a][1] + 1)) for a in cust_arch]
    )
    avg_items_per_order = 1.38
    scale_factor = (target_rows / avg_items_per_order) / raw_order_counts.sum()
    order_counts = np.maximum(1, np.round(raw_order_counts * scale_factor).astype(int))

    # Month seasonality weights (summer Mar-Jun & festive Oct-Nov & slight YoY growth)
    month_seasonal = {
        1: 0.88, 2: 0.82, 3: 1.05, 4: 1.18, 5: 1.24, 6: 1.12,
        7: 0.90, 8: 0.94, 9: 1.02, 10: 1.38, 11: 1.32, 12: 1.08,
    }

    all_dates = [start_date + timedelta(days=d) for d in range(total_days + 1)]
    date_weights = np.array(
        [
            month_seasonal[d.month]
            * (1.0 + 0.19 * (d.year - start_date.year))
            * (1.16 if d.weekday() >= 5 else 1.0)
            for d in all_dates
        ]
    )
    date_weights = date_weights / date_weights.sum()

    def _pick_customer_dates(arch: str, n: int) -> List[date]:
        if arch == "premium":
            # Very active across full timeline with guaranteed recent order
            recent_idx = int(rng.integers(max(0, total_days - 28), total_days + 1))
            if n == 1:
                return [all_dates[recent_idx]]
            earlier = rng.choice(total_days + 1, size=n - 1, p=date_weights)
            return sorted([all_dates[recent_idx]] + [all_dates[int(x)] for x in earlier])
        if arch == "loyal":
            recent_idx = int(rng.integers(max(0, total_days - 60), total_days + 1))
            if n == 1:
                return [all_dates[recent_idx]]
            earlier = rng.choice(total_days + 1, size=n - 1, p=date_weights)
            return sorted([all_dates[recent_idx]] + [all_dates[int(x)] for x in earlier])
        if arch == "at_risk":
            # Last purchase 180 to 480 days ago
            cutoff = max(60, total_days - 180)
            w = date_weights[:cutoff]
            w = w / w.sum()
            idxs = rng.choice(cutoff, size=n, p=w)
            return sorted([all_dates[int(x)] for x in idxs])
        if arch == "recent":
            low = max(0, total_days - 55)
            idxs = rng.integers(low, total_days + 1, size=n)
            return sorted([all_dates[int(x)] for x in idxs])
        if arch == "budget":
            idxs = rng.choice(total_days + 1, size=n, p=date_weights)
            return sorted([all_dates[int(x)] for x in idxs])
        # regular
        low = max(0, total_days - 360)
        w = date_weights[low:]
        w = w / w.sum()
        idxs = rng.choice(len(w), size=n, p=w) + low
        return sorted([all_dates[int(x)] for x in idxs])

    premium_brands = ["Nike", "Adidas", "Zara", "Levi's", "US Polo Assn"]
    budget_brands = ["Roadster", "HRX", "H&M"]
    mid_brands = ["Puma", "Uniqlo", "Adidas", "Levi's", "H&M"]

    rows: List[Dict] = []
    order_seq = 1

    for i in range(n_customers):
        cid = cust_ids[i]
        arch = cust_arch[i]
        city = str(cust_cities[i])
        state = state_map[city]
        age = int(cust_ages[i])
        n_orders = int(order_counts[i])
        order_dates = _pick_customer_dates(arch, n_orders)

        # Assign 1-2 preferred brands for loyalty consistency
        if arch in ("premium", "loyal"):
            pref_pool = premium_brands
        elif arch == "budget":
            pref_pool = budget_brands
        else:
            pref_pool = mid_brands
        preferred_brand = str(rng.choice(pref_pool))
        pref_platform = str(rng.choice(PLATFORMS, p=PLATFORM_WEIGHTS))
        pref_payment = str(rng.choice(PAYMENT_METHODS, p=PAYMENT_WEIGHTS))
        pref_size = str(rng.choice(SIZES, p=SIZE_WEIGHTS))

        for od in order_dates:
            oid = f"ORD-{od.year}-{order_seq:06d}"
            order_seq += 1

            if arch == "premium":
                items_in_order = int(rng.choice([1, 2, 3], p=[0.40, 0.42, 0.18]))
            elif arch == "loyal":
                items_in_order = int(rng.choice([1, 2, 3], p=[0.56, 0.34, 0.10]))
            elif arch == "budget":
                items_in_order = int(rng.choice([1, 2], p=[0.84, 0.16]))
            else:
                items_in_order = int(rng.choice([1, 2], p=[0.74, 0.26]))

            platform = pref_platform if rng.random() < 0.62 else str(rng.choice(PLATFORMS, p=PLATFORM_WEIGHTS))
            payment = pref_payment if rng.random() < 0.72 else str(rng.choice(PAYMENT_METHODS, p=PAYMENT_WEIGHTS))

            # Order status probabilities
            status_roll = rng.random()
            if status_roll < 0.855:
                base_status = "Completed"
            elif status_roll < 0.905:
                base_status = "Cancelled"
            elif status_roll < 0.950:
                base_status = "Returned"
            else:
                base_status = "Pending"

            for _ in range(items_in_order):
                if rng.random() < 0.56:
                    brand = preferred_brand
                elif arch == "premium":
                    brand = str(rng.choice(premium_brands))
                elif arch == "budget":
                    brand = str(rng.choice(budget_brands))
                else:
                    brand = str(rng.choice(brands, p=brand_weights))

                brand_prods = catalog_by_brand[brand]
                p_weights = np.array([p["popularity"] for p in brand_prods])
                p_weights = p_weights / p_weights.sum()
                prod = brand_prods[int(rng.choice(len(brand_prods), p=p_weights))]

                colour = str(rng.choice(COLOURS, p=COLOUR_WEIGHTS))
                size = pref_size if rng.random() < 0.78 else str(rng.choice(SIZES, p=SIZE_WEIGHTS))

                if arch == "premium":
                    qty = int(rng.choice([1, 2, 3, 4], p=[0.30, 0.38, 0.22, 0.10]))
                elif arch == "loyal":
                    qty = int(rng.choice([1, 2, 3], p=[0.50, 0.36, 0.14]))
                else:
                    qty = int(rng.choice([1, 2], p=[0.80, 0.20]))

                # Discount behavior (festive months higher + budget buyers chase discounts)
                festive_boost = 8.0 if od.month in (10, 11) else (4.0 if od.month in (1, 7) else 0.0)
                if arch == "budget":
                    disc = float(np.clip(rng.normal(24 + festive_boost, 8), 5, 50))
                elif arch == "premium":
                    disc = float(np.clip(rng.normal(6 + festive_boost * 0.4, 5), 0, 25))
                else:
                    disc = float(np.clip(rng.normal(12 + festive_boost * 0.6, 7), 0, 40))
                discount_pct = round(disc, 1)

                # Returned quantity & status coherence
                order_status = base_status
                returned_qty = 0
                if order_status == "Returned":
                    returned_qty = qty
                elif order_status == "Completed":
                    ret_prob = BRAND_SPECS[brand]["return_bias"] * prod["return_rate_mult"]
                    if qty >= 2 and rng.random() < ret_prob:
                        returned_qty = int(rng.integers(1, qty))
                        order_status = "Partially Returned"
                    elif qty == 1 and rng.random() < ret_prob * 0.45:
                        returned_qty = 1
                        order_status = "Returned"

                # Rating correlates mildly with return/discount satisfaction
                rating: float | None = None
                if order_status not in ("Cancelled", "Pending") and rng.random() < 0.76:
                    mu = 4.35 if returned_qty == 0 else 2.85
                    if brand in ("Nike", "Adidas", "Uniqlo", "Levi's"):
                        mu += 0.18
                    rating = round(float(np.clip(rng.normal(mu, 0.58), 1.0, 5.0)), 1)

                # Small fraction of realistic missing optional customer ages (~1.2%)
                cust_age_val: int | None = None if rng.random() < 0.012 else age

                rows.append(
                    {
                        "customer_id": cid,
                        "customer_age": cust_age_val,
                        "city": city,
                        "state": state,
                        "order_id": oid,
                        "product_id": prod["product_id"],
                        "product_name": prod["product_name"],
                        "brand_name": brand,
                        "tshirt_category": prod["tshirt_category"],
                        "colour": colour,
                        "size": size,
                        "quantity": qty,
                        "unit_price": prod["unit_price"],
                        "discount_pct": discount_pct,
                        "unit_cost": prod["unit_cost"],
                        "order_date": od.isoformat(),
                        "order_status": order_status,
                        "payment_method": payment,
                        "ecommerce_platform": platform,
                        "customer_rating": rating,
                        "returned_quantity": returned_qty,
                    }
                )

    df = pd.DataFrame(rows)
    return df


def save_sample_files(samples_dir: Path) -> Tuple[Path, Path]:
    """Generate and persist downloadable synthetic sample CSV & XLSX files."""
    samples_dir.mkdir(parents=True, exist_ok=True)
    csv_path = samples_dir / "retailiq_demo_tshirt_sales.csv"
    xlsx_path = samples_dir / "retailiq_demo_tshirt_sales.xlsx"
    if csv_path.exists() and xlsx_path.exists():
        return csv_path, xlsx_path

    df = generate_synthetic_sales_df(n_customers=2400, target_rows=18500, seed=42)
    df.to_csv(csv_path, index=False, encoding="utf-8")
    # Save a lightweight 2,500-row XLSX sample so downloads stay instant and crisp
    df_sample_xlsx = df.head(2500).copy()
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df_sample_xlsx.to_excel(writer, sheet_name="Sales_Data", index=False)
        meta = pd.DataFrame(
            [
                {"Notice": "SYNTHETIC DEMONSTRATION DATA ONLY"},
                {"Notice": "Generated strictly for RetailIQ analytics and K-Means segmentation demos."},
                {"Notice": "Does NOT represent real sales figures from any named brand."},
                {"Notice": "Currency: INR (Indian Rupee). Full 18,000+ row sample available in CSV format."},
            ]
        )
        meta.to_excel(writer, sheet_name="README_Synthetic_Notice", index=False)
    return csv_path, xlsx_path
