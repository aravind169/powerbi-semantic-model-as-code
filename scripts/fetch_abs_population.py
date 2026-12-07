"""Download Estimated Resident Population by state from the ABS Data API.

Source: Australian Bureau of Statistics, "Quarterly Population Estimates (ERP),
by State/Territory, Sex and Age" (dataflow ABS:ERP_Q), via
https://data.api.abs.gov.au. Licensed CC BY 4.0.

The latest available quarter is saved to ``data/reference/abs_state_population.csv``
and committed, so building the model never needs the network.

Run: ``python scripts/fetch_abs_population.py``
"""

from __future__ import annotations

import io
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "reference" / "abs_state_population.csv"
# Measure 1 = ERP, Sex 3 = persons, Age TOT = all ages, Regions 1-8 = states/territories.
URL = (
    "https://data.api.abs.gov.au/rest/data/ABS,ERP_Q,1.0.0/1.3.TOT.1+2+3+4+5+6+7+8.Q"
    "?startPeriod={period}&endPeriod={period}&format=csvfilewithlabels"
)
HEADERS = {"User-Agent": "abs-population-snapshot/1.0", "Accept": "text/csv"}
STATE_CODES = {
    "New South Wales": "NSW", "Victoria": "VIC", "Queensland": "QLD", "South Australia": "SA",
    "Western Australia": "WA", "Tasmania": "TAS", "Northern Territory": "NT",
    "Australian Capital Territory": "ACT",
}


def recent_quarters(today: date, count: int = 8) -> list[str]:
    """Quarters to try, newest first, e.g. ['2026-Q3', '2026-Q2', ...]."""
    year, quarter = today.year, (today.month - 1) // 3 + 1
    periods = []
    for _ in range(count):
        periods.append(f"{year}-Q{quarter}")
        year, quarter = (year, quarter - 1) if quarter > 1 else (year - 1, 4)
    return periods


def _get(url: str, timeout: int, attempts: int = 3) -> requests.Response:
    """GET with a few retries; the ABS API occasionally drops connections."""
    for attempt in range(1, attempts + 1):
        try:
            return requests.get(url, headers=HEADERS, timeout=timeout)
        except requests.ConnectionError:
            if attempt == attempts:
                raise
            time.sleep(5 * attempt)
    raise AssertionError("unreachable")


def fetch_quarter(period: str, timeout: int = 90) -> pd.DataFrame:
    """Population by state for one quarter; empty if the ABS has not published it yet."""
    response = _get(URL.format(period=period), timeout=timeout)
    if response.status_code == 404 or not response.text.strip():
        return pd.DataFrame()
    response.raise_for_status()
    raw = pd.read_csv(io.StringIO(response.text))
    return pd.DataFrame(
        {
            "state_name": raw["Region"],
            "state_code": raw["Region"].map(STATE_CODES),
            "population": raw["OBS_VALUE"].astype(int),
            "population_quarter": raw["TIME_PERIOD"],
        }
    ).sort_values("population", ascending=False)


def fetch_latest(today: date | None = None) -> pd.DataFrame:
    """Return the newest quarter the ABS has published."""
    for period in recent_quarters(today or date.today()):
        frame = fetch_quarter(period)
        if len(frame) == len(STATE_CODES):
            return frame
    raise RuntimeError("No complete ABS population quarter found in the last two years")


if __name__ == "__main__":
    population = fetch_latest()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    population.to_csv(OUTPUT, index=False)
    print(population.to_string(index=False))
    print(f"Saved to {OUTPUT}")
