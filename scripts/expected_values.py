"""Compute reference values for key measures directly from the CSVs with pandas.

Use these as UAT expectations: after a refresh in Power BI Desktop, a matrix of
the same measures should show identical numbers. A mismatch means a DAX or
relationship problem.

Run: ``python scripts/expected_values.py``
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"


def load_sales() -> pd.DataFrame:
    sales = pd.read_csv(DATA / "sales.csv", parse_dates=["order_date"])
    dates = pd.read_csv(DATA / "date.csv", parse_dates=["date"])
    stores = pd.read_csv(DATA / "store.csv")
    states = pd.read_csv(DATA / "state.csv")
    return (
        sales.merge(dates[["date", "financial_year"]], left_on="order_date", right_on="date")
        .merge(stores[["store_id", "state_code"]], on="store_id")
        .merge(states[["state_code", "region", "population"]], on="state_code")
    )


def by_financial_year(sales: pd.DataFrame) -> pd.DataFrame:
    """Total Sales, Gross Margin % and Average Order Value by financial year."""
    grouped = sales.groupby("financial_year").agg(
        total_sales=("net_amount", "sum"), total_cost=("cost_amount", "sum"), orders=("order_id", "nunique")
    )
    return pd.DataFrame(
        {
            "Total Sales": grouped["total_sales"].round(0).astype(int),
            "Gross Margin %": ((1 - grouped["total_cost"] / grouped["total_sales"]) * 100).round(1),
            "Order Count": grouped["orders"],
            "Average Order Value": (grouped["total_sales"] / grouped["orders"]).round(2),
        }
    )


def by_region(sales: pd.DataFrame) -> pd.DataFrame:
    """Total Sales, % of Grand Total and Sales per 1,000 Residents by region."""
    states = pd.read_csv(DATA / "state.csv")
    population = states.groupby("region")["population"].sum()
    total = sales.groupby("region")["net_amount"].sum()
    return pd.DataFrame(
        {
            "Total Sales": total.round(0).astype(int),
            "Sales % of Grand Total": (total / total.sum() * 100).round(1),
            "Total Population": population,
            "Sales per 1,000 Residents": (total / population * 1000).round(2),
        }
    ).sort_values("Total Sales", ascending=False)


def visible_to(user_email: str, sales: pd.DataFrame) -> float:
    """Total Sales the Regional Manager role would show for ``user_email``."""
    mapping = pd.read_csv(DATA / "user_region.csv")
    regions = mapping.loc[mapping["user_email"] == user_email, "region"]
    return round(float(sales.loc[sales["region"].isin(regions), "net_amount"].sum()), 2)


if __name__ == "__main__":
    sales = load_sales()
    print("By financial year\n", by_financial_year(sales).to_string(), "\n")
    print("By region\n", by_region(sales).to_string(), "\n")
    for user in pd.read_csv(DATA / "user_region.csv")["user_email"].unique():
        print(f"RLS {user}: Total Sales = {visible_to(user, sales):,.2f}")
