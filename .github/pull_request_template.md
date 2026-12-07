## What changed and why

<!-- Link the work item. Describe the business change, not just the technical one. -->

## Type of change

- [ ] New or changed measure
- [ ] Table, column or relationship change
- [ ] Row-level security change
- [ ] Power Query / data source change
- [ ] Report-only change

## Model checklist

- [ ] Every new or changed measure has a `///` description, a `formatString` and a `displayFolder`
- [ ] `python scripts/validate_tmdl.py RetailSales.SemanticModel/definition --catalog docs/measures.md` passes and the catalogue is committed
- [ ] New key and foreign-key columns are hidden; no implicit measures were added
- [ ] Relationships are single-direction, one-to-many, unless the PR explains why not
- [ ] Measure names follow existing conventions (e.g. `Sales PY`, `Sales YoY %`)
- [ ] No hard-coded file paths or credentials in Power Query (use parameters)

## Testing

- [ ] Refreshed in Power BI Desktop with no errors
- [ ] Key numbers match `python scripts/expected_values.py` (paste a screenshot or table)
- [ ] RLS tested with **Modeling > View as > Regional Manager** for at least two users
- [ ] Performance checked in Performance Analyzer for any new visual or complex measure

## Deployment

- [ ] Safe to deploy to **Test** after merge
- [ ] Release notes / business sign-off needed before **Prod**
