| Display folder | Measure | Format | Description |
| --- | --- | --- | --- |
| 1. Base Measures | Active Customers | `#,0` | Number of distinct customers who bought in the current context. |
| 1. Base Measures | Average Order Value | `$#,0.00` | Average net sales per order. |
| 1. Base Measures | Gross Margin % | `0.0%` | Gross Profit as a share of Total Sales. Blank when there are no sales. |
| 1. Base Measures | Gross Profit | `$#,0` | Total Sales minus Total Cost. |
| 1. Base Measures | Order Count | `#,0` | Number of distinct orders (an order can have several lines). |
| 1. Base Measures | Total Cost | `$#,0` | Cost of goods sold for the lines in context, in AUD. |
| 1. Base Measures | Total Sales | `$#,0` | Net sales after discounts, in AUD. |
| 1. Base Measures | Units Sold | `#,0` | Number of units sold. |
| 2. Time Intelligence | Sales FYTD | `$#,0` | Australian financial-year-to-date Total Sales (July to June). Uses the Financial Year column, so it does not depend on locale-specific year-end strings. |
| 2. Time Intelligence | Sales FYTD PY | `$#,0` | Financial-year-to-date Total Sales for the same point in the prior financial year. |
| 2. Time Intelligence | Sales MTD | `$#,0` | Month-to-date Total Sales. |
| 2. Time Intelligence | Sales PY | `$#,0` | Total Sales for the same period one year earlier. |
| 2. Time Intelligence | Sales Rolling 12M | `$#,0` | Total Sales for the 12 months ending on the last visible date. |
| 2. Time Intelligence | Sales YoY | `+$#,0;-$#,0;$0` | Change in Total Sales versus the same period last year. Blank when there is no prior-year data. |
| 2. Time Intelligence | Sales YoY % | `+0.0%;-0.0%;0.0%` | Percentage change in Total Sales versus the same period last year. |
| 3. Running Totals | Sales Running Total | `$#,0` | Cumulative Total Sales from the first date in the model up to the last visible date. |
| 3. Running Totals | Units Running Total | `#,0` | Cumulative Units Sold up to the last visible date. |
| 4. Share of Total | Sales % of Category | `0.0%` | Total Sales as a share of the product's category. Use with Product Name or Category on rows. |
| 4. Share of Total | Sales % of Grand Total | `0.0%` | Total Sales as a share of all sales the user is allowed to see (row-level security still applies). |
| 4. Share of Total | Sales % of Visual Total | `0.0%` | Total Sales as a share of the total shown in the visual, respecting slicers and page filters. |
| 5. Population | Sales per 1,000 Residents | `$#,0.00` | Total Sales per 1,000 residents, using ABS population. Use with State or Region on rows. |
| 5. Population | Total Population | `#,0` | Estimated resident population (ABS) of the states in the current filter context. |
