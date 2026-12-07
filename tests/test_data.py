"""The CSVs the model imports must form a valid star schema, or relationships will break on refresh."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def tables() -> dict[str, pd.DataFrame]:
    names = ["sales", "date", "customer", "product", "store", "state", "user_region"]
    return {name: pd.read_csv(DATA / f"{name}.csv") for name in names}


@pytest.mark.parametrize(
    ("table", "key"),
    [("date", "date"), ("customer", "customer_id"), ("product", "product_id"), ("store", "store_id"), ("state", "state_code")],
)
def test_dimension_keys_are_unique(tables: dict[str, pd.DataFrame], table: str, key: str) -> None:
    assert tables[table][key].is_unique
    assert tables[table][key].notna().all()


def test_sales_grain_is_unique(tables: dict[str, pd.DataFrame]) -> None:
    assert not tables["sales"].duplicated(["order_id", "line_number"]).any()


@pytest.mark.parametrize(
    ("fact_column", "dimension", "key"),
    [
        ("order_date", "date", "date"),
        ("customer_id", "customer", "customer_id"),
        ("product_id", "product", "product_id"),
        ("store_id", "store", "store_id"),
    ],
)
def test_every_sales_foreign_key_has_a_dimension_row(
    tables: dict[str, pd.DataFrame], fact_column: str, dimension: str, key: str
) -> None:
    assert tables["sales"][fact_column].isin(tables[dimension][key]).all()


def test_date_table_is_contiguous_whole_financial_years(tables: dict[str, pd.DataFrame]) -> None:
    dates = pd.to_datetime(tables["date"]["date"])
    assert (dates.diff().dropna() == pd.Timedelta(days=1)).all()
    assert (dates.min().month, dates.min().day) == (7, 1)
    assert (dates.max().month, dates.max().day) == (6, 30)


def test_store_states_and_security_regions_exist(tables: dict[str, pd.DataFrame]) -> None:
    assert tables["store"]["state_code"].isin(tables["state"]["state_code"]).all()
    assert tables["user_region"]["region"].isin(tables["state"]["region"]).all()


def test_abs_population_snapshot_is_complete(tables: dict[str, pd.DataFrame]) -> None:
    state = tables["state"]
    assert set(state["state_code"]) == {"NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"}
    assert state["population"].sum() > 25_000_000  # Australia's population is over 27 million
