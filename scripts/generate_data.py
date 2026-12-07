"""Generate the seeded synthetic star schema CSVs that the Power BI model imports.

Customers and stores are spread across states in proportion to real ABS
population figures (``data/reference/abs_state_population.csv``). All
customers, products, stores and sales are fictional.

Run: ``python scripts/generate_data.py``
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

SEED = 11
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
POPULATION_CSV = DATA_DIR / "reference" / "abs_state_population.csv"
SALES_START, SALES_END = date(2023, 7, 1), date(2025, 12, 31)  # FY2024 to mid FY2026
CALENDAR_START, CALENDAR_END = date(2023, 7, 1), date(2026, 6, 30)  # whole financial years
N_CUSTOMERS, N_PRODUCTS, N_ORDERS = 1_500, 120, 18_000

STATE_REGION = {
    "NSW": "East", "ACT": "East", "QLD": "North", "NT": "North",
    "VIC": "South", "TAS": "South", "SA": "Central", "WA": "West",
}
STATE_CITIES = {
    "NSW": ["Sydney", "Newcastle", "Wollongong"], "VIC": ["Melbourne", "Geelong", "Ballarat"],
    "QLD": ["Brisbane", "Gold Coast", "Townsville"], "WA": ["Perth", "Bunbury"],
    "SA": ["Adelaide", "Mount Gambier"], "TAS": ["Hobart"], "ACT": ["Canberra"], "NT": ["Darwin"],
}
CATEGORIES = {
    "Outdoor": (40, 450), "Kitchen": (15, 320), "Home": (20, 380), "Electronics": (25, 600), "Sport": (20, 280),
}
SEGMENTS = ["Consumer", "Premium", "Business"]
# Fictional users for demonstrating dynamic row-level security.
USER_REGIONS = [
    ("east.manager@example.com", "East"),
    ("north.manager@example.com", "North"),
    ("south.manager@example.com", "South"),
    ("central.manager@example.com", "Central"),
    ("west.manager@example.com", "West"),
    ("southern.states.lead@example.com", "South"),
    ("southern.states.lead@example.com", "Central"),
]


def build_states() -> pd.DataFrame:
    population = pd.read_csv(POPULATION_CSV)
    population["region"] = population["state_code"].map(STATE_REGION)
    return population[["state_code", "state_name", "region", "population", "population_quarter"]]


def build_stores(states: pd.DataFrame) -> pd.DataFrame:
    rows = [
        {"store_id": f"S{n:03d}", "store_name": f"{city} Store", "city": city, "state_code": state}
        for n, (state, city) in enumerate(
            ((s, c) for s in states["state_code"] for c in STATE_CITIES[s]), start=1
        )
    ]
    return pd.DataFrame(rows)


def build_customers(rng: np.random.Generator, fake: Faker, states: pd.DataFrame) -> pd.DataFrame:
    weights = states["population"] / states["population"].sum()
    return pd.DataFrame(
        {
            "customer_id": [f"C{n:05d}" for n in range(1, N_CUSTOMERS + 1)],
            "customer_name": [fake.name() for _ in range(N_CUSTOMERS)],
            "segment": rng.choice(SEGMENTS, size=N_CUSTOMERS, p=[0.7, 0.2, 0.1]),
            "state_code": rng.choice(states["state_code"], size=N_CUSTOMERS, p=weights),
        }
    )


def build_products(rng: np.random.Generator, fake: Faker) -> pd.DataFrame:
    categories = rng.choice(list(CATEGORIES), size=N_PRODUCTS)
    prices = [round(float(rng.uniform(*CATEGORIES[c]))) - 0.01 for c in categories]
    return pd.DataFrame(
        {
            "product_id": [f"P{n:04d}" for n in range(1, N_PRODUCTS + 1)],
            "product_name": [f"{c} {fake.bothify('??-###').upper()}" for c in categories],
            "category": categories,
            "list_price": prices,
            "unit_cost": [round(p * float(rng.uniform(0.45, 0.75)), 2) for p in prices],
        }
    )


def build_dates() -> pd.DataFrame:
    days = pd.date_range(CALENDAR_START, CALENDAR_END, freq="D")
    fy_end_year = days.year + (days.month >= 7)
    return pd.DataFrame(
        {
            "date": days.date,
            "year": days.year,
            "quarter": "Q" + days.quarter.astype(str),
            "month_number": days.month,
            "month_name": days.strftime("%b"),
            "month_year": days.strftime("%b %Y"),
            "month_start": days.to_period("M").start_time.date,
            "financial_year": "FY" + pd.Index(fy_end_year).astype(str),
            "fy_month_number": (days.month - 7) % 12 + 1,
            "day_of_week": days.strftime("%a"),
            "day_of_week_number": days.day_of_week + 1,
            "is_weekend": days.day_of_week >= 5,
        }
    )


def build_sales(
    rng: np.random.Generator, customers: pd.DataFrame, products: pd.DataFrame, stores: pd.DataFrame
) -> pd.DataFrame:
    days = pd.date_range(SALES_START, SALES_END, freq="D")
    weights = (1 + 0.1 * np.arange(len(days)) / 365) * np.where(days.month == 12, 1.6, 1.0)
    order_dates = rng.choice(days.date, size=N_ORDERS, p=weights / weights.sum())
    order_customers = rng.integers(0, len(customers), N_ORDERS)

    # Customers mostly shop at a store in their own state.
    stores_by_state = stores.groupby("state_code")["store_id"].apply(list).to_dict()
    popularity = rng.dirichlet(np.ones(len(products)) * 0.6)
    rows = []
    for n, (order_date, cust_idx) in enumerate(zip(order_dates, order_customers), start=1):
        customer = customers.iloc[cust_idx]
        store_id = rng.choice(stores_by_state[customer["state_code"]]) if rng.random() < 0.85 else rng.choice(
            stores["store_id"]
        )
        for line, prod_idx in enumerate(rng.choice(len(products), size=rng.integers(1, 4), replace=False, p=popularity), 1):
            product = products.iloc[prod_idx]
            quantity = int(rng.choice([1, 2, 3], p=[0.75, 0.2, 0.05]))
            discount = float(rng.choice([0, 0.1, 0.2], p=[0.75, 0.18, 0.07]))
            rows.append(
                {
                    "order_id": f"O{n:06d}",
                    "line_number": line,
                    "order_date": order_date,
                    "customer_id": customer["customer_id"],
                    "product_id": product["product_id"],
                    "store_id": store_id,
                    "quantity": quantity,
                    "net_amount": round(quantity * product["list_price"] * (1 - discount), 2),
                    "cost_amount": round(quantity * product["unit_cost"], 2),
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    rng = np.random.default_rng(SEED)
    fake = Faker("en_AU")
    fake.seed_instance(SEED)

    states = build_states()
    stores = build_stores(states)
    customers = build_customers(rng, fake, states)
    products = build_products(rng, fake)
    tables = {
        "state": states,
        "store": stores,
        "customer": customers,
        "product": products,
        "date": build_dates(),
        "sales": build_sales(rng, customers, products, stores),
        "user_region": pd.DataFrame(USER_REGIONS, columns=["user_email", "region"]),
    }
    for name, frame in tables.items():
        frame.to_csv(DATA_DIR / f"{name}.csv", index=False)
        print(f"data/{name}.csv: {len(frame):,} rows")


if __name__ == "__main__":
    main()
