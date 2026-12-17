-- May and June churn, one row per month, written as two separate counts.
SELECT month, numerator, denominator, numerator / NULLIF(denominator, 0) AS value
FROM (
  SELECT
    '2026-05' AS month,
    COUNT(DISTINCT CASE
      WHEN people.churn_date >= DATE '2026-05-01' AND people.churn_date < DATE '2026-06-01' THEN people.id
    END)::DOUBLE AS numerator,
    COUNT(DISTINCT CASE
      WHEN people.start_date < DATE '2026-05-01'
       AND (people.churn_date IS NULL OR people.churn_date >= DATE '2026-05-01') THEN people.id
    END)::DOUBLE AS denominator
  FROM customers AS people
  UNION ALL
  SELECT
    '2026-06' AS month,
    COUNT(DISTINCT CASE
      WHEN people.churn_date >= DATE '2026-06-01' AND people.churn_date < DATE '2026-07-01' THEN people.id
    END)::DOUBLE,
    COUNT(DISTINCT CASE
      WHEN people.start_date < DATE '2026-06-01'
       AND (people.churn_date IS NULL OR people.churn_date >= DATE '2026-06-01') THEN people.id
    END)::DOUBLE
  FROM customers AS people
) hand_churn
