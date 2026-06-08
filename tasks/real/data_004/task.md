# Task: JOIN 3 CSV Files on Composite Key

## Objective
Join three CSV files (`users.csv`, `orders.csv`, `reviews.csv`) on the `user_id` key and produce an aggregated summary.

## Input Files

- **users.csv** - 10 users with columns: `id`, `name`, `department`
- **orders.csv** - 15 orders with columns: `order_id`, `user_id`, `product`, `amount`
- **reviews.csv** - 12 reviews with columns: `review_id`, `user_id`, `product`, `rating`

## Steps

1. Read `users.csv` and parse all user records. Note the `id` column maps to `user_id` in the other files.
2. Read `orders.csv` and parse all order records.
3. Read `reviews.csv` and parse all review records.
4. Group orders by `user_id` and compute: count of orders (`total_orders`) and sum of `amount` (`total_amount`).
5. Group reviews by `user_id` and compute: average `rating` (`avg_rating`).
6. Perform a LEFT JOIN from users to the order aggregations on `users.id = orders.user_id`.
7. Perform a LEFT JOIN from the result to the review aggregations on `users.id = reviews.user_id`.
8. For users with no orders, set `total_orders=0` and `total_amount=0.00`.
9. For users with no reviews, set `avg_rating=0.0`.
10. Round `total_amount` to 2 decimal places and `avg_rating` to 2 decimal places.
11. Sort the output by `user_id` ascending.
12. Write the result to `joined.csv` with columns: `user_id,name,department,total_orders,total_amount,avg_rating`
13. Validate the output using `validate.py`.

## Expected Output
`joined.csv` with exactly 10 rows (one per user), sorted by user_id. Every user must appear even if they have no orders or reviews.

## Constraints
- Pure Python only (no pandas, no external libraries)
- Handle floating point rounding carefully
