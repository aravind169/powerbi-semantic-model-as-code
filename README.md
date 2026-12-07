# Power BI Semantic Model as Code

[![validate](https://github.com/aravind169/powerbi-semantic-model-as-code/actions/workflows/validate.yml/badge.svg)](https://github.com/aravind169/powerbi-semantic-model-as-code/actions/workflows/validate.yml)
![Power BI](https://img.shields.io/badge/Power%20BI-PBIP%20%2F%20TMDL-F2C811)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

A Power BI semantic model kept as **plain-text source code**. It uses the Power BI Project (PBIP) format, with the model in **TMDL**, so every measure, relationship and security rule can be reviewed in a pull request and checked automatically in CI.

- **Star schema** with a sales fact, Date, Customer, Product, Store and State dimensions
- **22 DAX measures** with descriptions, format strings and display folders: base, time intelligence (YoY, FYTD on the **Australian July-June financial year**, rolling 12 months), running totals and % of total
- **Dynamic row-level security** by region, driven by a user-to-region mapping table
- **Real public data:** state population from the **Australian Bureau of Statistics** Data API (ERP, 2026-Q1), used for per-capita measures and to place the synthetic customers realistically
- A **TMDL validator** that runs in CI and enforces modelling standards on every push
- A **Git workflow** (feature branches → pull request review → Dev/Test/Prod) with a PR checklist

> Sales, customers, products and stores are **synthetic** (a seeded Python generator). State population is real ABS data, licensed CC BY 4.0 and committed as a snapshot in [`data/reference/`](data/reference/abs_state_population.csv).

---

## Architecture

```mermaid
flowchart LR
    ABS[ABS Data API<br/>ERP by state] -->|fetch_abs_population.py| REF[abs_state_population.csv]
    REF --> GEN[generate_data.py<br/>seeded synthetic data]
    GEN --> CSV[(data/*.csv<br/>star schema)]
    CSV -->|Power Query<br/>DataFolder parameter| SM[RetailSales.SemanticModel<br/>TMDL]
    SM --> RPT[RetailSales.Report]
    SM -->|validate_tmdl.py| CI{{GitHub Actions}}
    CSV -->|pytest data tests| CI
    CI -->|pass| PR[Pull request<br/>review + merge]
    PR --> DEV[Dev workspace] --> TEST[Test workspace] --> PROD[Prod workspace]
```

### Model diagram

```mermaid
erDiagram
    Sales }o--|| Date : "Order Date"
    Sales }o--|| Customer : "Customer ID"
    Sales }o--|| Product : "Product ID"
    Sales }o--|| Store : "Store ID"
    Store }o--|| State : "State Code"
    State ||..o{ UserRegion : "RLS lookup (no relationship)"

    Sales {
        string OrderID
        date OrderDate FK
        int Quantity
        decimal NetAmount
        decimal CostAmount
    }
    Date {
        date Date PK
        string FinancialYear
        string MonthYear
    }
    State {
        string StateCode PK
        string Region
        int Population "ABS ERP"
    }
    UserRegion {
        string UserEmail
        string Region
    }
```

### Repository layout

```
RetailSales.pbip                          <- open this in Power BI Desktop
RetailSales.SemanticModel/definition/
    database.tmdl, model.tmdl             model settings (en-AU, implicit measures off)
    expressions.tmdl                      DataFolder parameter
    relationships.tmdl                    5 single-direction, one-to-many relationships
    tables/*.tmdl                         columns, measures, Power Query partitions
    roles/Regional Manager.tmdl           dynamic RLS
RetailSales.Report/                       report definition (one starter page)
data/                                     synthetic CSVs + ABS reference snapshot
scripts/
    fetch_abs_population.py               download ABS population (optional refresh)
    generate_data.py                      seeded synthetic star schema
    validate_tmdl.py                      standards linter + measure catalogue
    expected_values.py                    UAT reference numbers computed in pandas
docs/measures.md                          generated measure catalogue
.github/pull_request_template.md          PR checklist
```

---

## DAX measures

All measures live on the `Sales` table in numbered display folders. The full, generated list with descriptions is in **[docs/measures.md](docs/measures.md)**.

| Folder | Measures |
| --- | --- |
| 1. Base Measures | Total Sales, Total Cost, Gross Profit, Gross Margin %, Units Sold, Order Count, Average Order Value, Active Customers |
| 2. Time Intelligence | Sales PY, Sales YoY, Sales YoY %, Sales MTD, Sales FYTD, Sales FYTD PY, Sales Rolling 12M |
| 3. Running Totals | Sales Running Total, Units Running Total |
| 4. Share of Total | Sales % of Grand Total, Sales % of Visual Total, Sales % of Category |
| 5. Population | Total Population, Sales per 1,000 Residents |

Example: the financial-year-to-date measure avoids `DATESYTD(..., "30/6")` because that year-end string is parsed using locale settings. It filters on the `Financial Year` column instead:

```dax
/// Australian financial-year-to-date Total Sales (July to June).
measure 'Sales FYTD' =
    VAR _lastVisibleDate = MAX ( 'Date'[Date] )
    VAR _financialYear = MAX ( 'Date'[Financial Year] )
    RETURN
        CALCULATE (
            [Total Sales],
            REMOVEFILTERS ( 'Date' ),
            'Date'[Financial Year] = _financialYear,
            'Date'[Date] <= _lastVisibleDate
        )
    formatString: \$#,0
    displayFolder: 2. Time Intelligence
```

## Dynamic row-level security

One role, **Regional Manager**, serves every region. It filters `State` to the regions mapped to the signed-in user, and that filter flows to `Store` and then `Sales`:

```dax
tablePermission State =
    State[Region]
        IN CALCULATETABLE (
            VALUES ( 'User Region'[Region] ),
            'User Region'[User Email] = USERPRINCIPALNAME ()
        )
```

- `User Region` is **hidden and disconnected**, so it can't create ambiguous filter paths and doesn't need bidirectional filtering.
- A user can map to **several regions**. For example, `southern.states.lead@example.com` sees South and Central.
- Adding a manager is a **data change, not a model change**: add a row to the mapping. In production the mapping would come from an HR or entitlement source.
- `Sales % of Grand Total` uses `REMOVEFILTERS()`, which can't remove RLS, so a manager's "100%" is their own regions.

To test in Power BI Desktop: **Modeling → View as → Other user** (e.g. `east.manager@example.com`) **+ Regional Manager**.

---

## How to open it in Power BI Desktop

There's no `.pbix` file. The PBIP text files *are* the source, and Power BI Desktop opens them directly.

1. Install **Power BI Desktop** (any 2024 or later release). In older versions, enable *File → Options → Preview features → Power BI Project (.pbip) save option* and *Store semantic model using TMDL format*.
2. Clone the repo:
   ```bash
   git clone https://github.com/aravind169/powerbi-semantic-model-as-code.git
   ```
3. Open **`RetailSales.pbip`**.
4. Go to **Transform data → Edit parameters** and set **DataFolder** to the full path of the `data` folder in your clone (e.g. `C:\Repos\powerbi-semantic-model-as-code\data`).
5. Select **Refresh**. Then build visuals on the starter page, or check numbers against the reference values below.
6. Save. Desktop writes changes back to the TMDL files, and `git diff` shows exactly what changed.

To regenerate the data or rerun the checks (Python 3.11+):

```bash
pip install -r requirements.txt
python scripts/generate_data.py                       # rebuild data/*.csv (seeded)
python scripts/validate_tmdl.py RetailSales.SemanticModel/definition --catalog docs/measures.md
python -m pytest                                      # 24 tests
python scripts/expected_values.py                     # UAT reference numbers
python scripts/fetch_abs_population.py                # optional: refresh ABS snapshot
```

---

## What the tests and CI check

**`scripts/validate_tmdl.py`** is a dependency-free TMDL linter. It runs on every push and pull request and fails the build if:

| Rule | Why it matters |
| --- | --- |
| A measure has no `///` description | Descriptions show as tooltips in the field list and power the measure catalogue |
| A measure has no `formatString` | Prevents "0.384615" showing where users expect "38.5%" |
| A measure has no `displayFolder` | Keeps 20+ measures navigable |
| Two measures share a name, or a measure shares a column's name | Avoids ambiguous references |
| A measure references a measure that doesn't exist | Catches broken renames before Desktop does |
| A relationship points at a missing table or column | Catches broken renames in the model |
| A foreign-key column is visible | Stops users dragging keys instead of dimension attributes |
| No table is marked as a date table | Time intelligence needs a marked date table |
| A role has no table permission, or targets a missing table | Prevents a role that silently filters nothing |

CI also regenerates `docs/measures.md` and fails if it differs from the committed copy, so the catalogue can't go stale.

**pytest (24 tests):**
- `tests/test_validate_tmdl.py`: the real model passes. Each rule is proven to fire by copying the model, breaking it on purpose (removing a description, renaming a referenced measure, un-hiding a key...) and asserting the right rule is reported.
- `tests/test_data.py`: the CSVs form a valid star schema. Dimension keys are unique, every fact foreign key resolves, the date table is contiguous whole financial years, security regions exist, and the ABS snapshot has all 8 states and territories.

```
$ python scripts/validate_tmdl.py RetailSales.SemanticModel/definition
Checked 7 tables, 22 measures, 5 relationships, 1 roles.
TMDL validation passed.
```

## Sample output: UAT reference values

`scripts/expected_values.py` computes key measures independently in pandas. After a refresh, a matrix in Power BI should show the same numbers.

**By financial year**

| Financial Year | Total Sales | Gross Margin % | Order Count | Average Order Value |
| --- | --- | --- | --- | --- |
| FY2024 | $3,475,217 | 38.7% | 6,737 | $515.84 |
| FY2025 | $3,670,628 | 38.3% | 7,220 | $508.40 |
| FY2026 (Jul–Dec) | $2,085,343 | 38.6% | 4,043 | $515.79 |

**By region**, with ABS population

| Region | Total Sales | Sales % of Grand Total | Total Population (ABS) | Sales per 1,000 Residents |
| --- | --- | --- | --- | --- |
| East (NSW, ACT) | $2,888,662 | 31.3% | 9,159,773 | $315.36 |
| South (VIC, TAS) | $2,625,477 | 28.4% | 7,734,912 | $339.43 |
| North (QLD, NT) | $2,049,438 | 22.2% | 6,008,360 | $341.10 |
| West (WA) | $999,521 | 10.8% | 3,096,222 | $322.82 |
| Central (SA) | $668,090 | 7.2% | 1,916,836 | $348.54 |

**RLS:** viewing as `east.manager@example.com` shows Total Sales of **$2,888,662.21**. Viewing as `southern.states.lead@example.com` (South + Central) shows **$3,293,566.99**.

---

## Git workflow

```mermaid
gitGraph
    commit id: "main"
    branch feature/sales-fytd
    checkout feature/sales-fytd
    commit id: "Add Sales FYTD"
    commit id: "Update catalogue"
    checkout main
    merge feature/sales-fytd id: "PR #12 reviewed"
    commit id: "Deploy Dev -> Test"
    commit id: "Sign-off -> Prod"
```

1. **Branch per change.** `feature/<short-name>` from `main`. Never commit directly to `main` (protected branch).
2. **Develop in Desktop.** Open the `.pbip`, make the change and save. Desktop rewrites only the affected TMDL files, so the diff is small and readable.
3. **Validate locally.** Run `validate_tmdl.py` and `pytest`, and compare key numbers with `expected_values.py`.
4. **Open a pull request** (a merge request in GitLab or Azure DevOps). The [PR template](.github/pull_request_template.md) adds the checklist. CI must pass before merge.
5. **Review.** A second developer reviews the TMDL diff. Reviewing a DAX change as text is far easier than comparing two `.pbix` files.
6. **Merge and deploy:**
   - **Dev:** the Fabric workspace is connected to `main` with Git integration, so merged changes sync automatically.
   - **Test:** promoted with a **Fabric deployment pipeline**. Deployment rules switch the `DataFolder` / connection parameters to test sources. Business users do UAT against the reference numbers.
   - **Prod:** promoted after sign-off, with a release note. Rollback means reverting the merge commit and redeploying.

### Sample PR checklist

- [ ] Every new or changed measure has a description, format string and display folder
- [ ] Validator passes and `docs/measures.md` is committed
- [ ] New key columns hidden; no implicit measures
- [ ] Relationships single-direction one-to-many (or the exception is explained)
- [ ] No hard-coded paths or credentials in Power Query
- [ ] Refreshed in Desktop without errors; key numbers match `expected_values.py`
- [ ] RLS tested with *View as* for at least two users
- [ ] New visuals and complex measures checked in Performance Analyzer

---

## Tech stack

Power BI Desktop (PBIP / TMDL) · DAX · Power Query (M) · Python (pandas, Faker, requests) · ABS Data API (SDMX) · pytest · GitHub Actions

## What I'd do next

- **Calculation groups** for time intelligence, so PY, YoY and YTD work for any base measure instead of being repeated per measure.
- **Best Practice Analyzer** rules from Tabular Editor in CI, alongside the custom validator.
- **Automated deployment.** Use the Fabric REST APIs or `fabric-cicd` to deploy to Test and Prod from the pipeline after approval, with parameter rules per stage.
- **DAX query tests** that run measures against a deployed Dev model with the XMLA endpoint and assert against `expected_values.py`.
- **Source from a warehouse.** Point the partitions at a Fabric Lakehouse or Azure SQL star schema (like my [retail-star-schema-pipeline](https://github.com/aravind169/retail-star-schema-pipeline)) instead of CSVs.

---

## Author

**Aravind Sanjeevi**, Business Intelligence Developer, Adelaide · [LinkedIn](https://www.linkedin.com/in/aravind-sanjeevi)

Licensed under the [MIT Licence](LICENSE). ABS data © Commonwealth of Australia, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
