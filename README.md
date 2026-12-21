# UAE Retail BI Command Centre

A business intelligence project analysing 2 years of sales for a fictional UAE retail chain (12 stores, 5,000 customers, 6 product categories, in AED).

## Business questions
1. Which stores and emirates make the most profit?
2. Where are we losing margin because of discounts?
3. Which customers are we about to lose?

## Tools
Python, SQL (SQLite), Power BI

## How to run
1. `pip install pandas numpy`
2. `python generate_data.py` (creates the dataset in `data/`)
3. Open `data/retail.db` and run the queries in `sql/analysis_queries.sql`

## Key findings so far
- **Discounts cut profit:** margin falls from 33.6% with no discount to 5.9% at a 30% discount.
- **Electronics loses money on deep discounts:** margin is -7.3% at discounts of 25% or more, while every other category stays profitable.
- **Electronics is also the fastest growing category:** revenue grew 21.5% from 2024 to 2025.
- ![Discount margin heatmap](docs/charts/02_discount_margin_heatmap.png)

**Recommendation:** cap electronics discounts at 20%.

## Status
- [x] Data generated
- [x] SQL analysis
- [ ] Python notebook and charts
- [ ] Power BI dashboard