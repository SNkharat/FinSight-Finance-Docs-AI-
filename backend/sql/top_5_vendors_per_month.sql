-- Week 1 challenge: top 5 vendors by spend per month.
--
-- Run (PowerShell):
--   Get-Content backend/sql/top_5_vendors_per_month.sql | docker compose exec -T db psql -U finsight -d finsight
-- Run (Linux/Mac):
--   docker compose exec -T db psql -U finsight -d finsight < backend/sql/top_5_vendors_per_month.sql
--
-- Same result as finance.queries.top_vendors_per_month() in the Django ORM.

WITH monthly AS (
    -- Step 1: total spend per vendor per month
    SELECT
        date_trunc('month', i.invoice_date)::date AS month,
        v.id   AS vendor_id,
        v.name AS vendor_name,
        SUM(i.total) AS spend
    FROM finance_invoice i
    JOIN finance_vendor v ON v.id = i.vendor_id
    GROUP BY 1, 2, 3
),
ranked AS (
    -- Step 2: rank vendors inside each month (rank restarts at 1 every month)
    SELECT
        *,
        RANK() OVER (PARTITION BY month ORDER BY spend DESC) AS rnk
    FROM monthly
)
-- Step 3: keep the top 5 of each month
SELECT month, rnk, vendor_id, vendor_name, spend
FROM ranked
WHERE rnk <= 5
ORDER BY month, rnk, vendor_name;
