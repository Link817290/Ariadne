# Task: Generate sales report

Read `sales.json` and produce `report.json` with:

1. `total_revenue`: sum of (quantity * unit_price) across all records
2. `by_product`: dict mapping product name -> {total_qty, total_revenue, avg_price}
3. `by_region`: dict mapping region -> total_revenue
4. `by_month`: dict mapping "YYYY-MM" -> total_revenue
5. `top_product`: product name with highest total revenue
