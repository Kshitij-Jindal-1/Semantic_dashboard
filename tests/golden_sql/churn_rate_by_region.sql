-- June 2026 churn by region.
SELECT
  people.region AS region,
  COUNT(DISTINCT CASE
    WHEN people.churn_date >= DATE '2026-06-01' AND people.churn_date < DATE '2026-07-01' THEN people.id
  END)::DOUBLE AS numerator,
  COUNT(DISTINCT CASE
    WHEN people.start_date < DATE '2026-06-01'
     AND (people.churn_date IS NULL OR people.churn_date >= DATE '2026-06-01') THEN people.id
  END)::DOUBLE AS denominator,
  COUNT(DISTINCT CASE
    WHEN people.churn_date >= DATE '2026-06-01' AND people.churn_date < DATE '2026-07-01' THEN people.id
  END)::DOUBLE
  / COUNT(DISTINCT CASE
    WHEN people.start_date < DATE '2026-06-01'
     AND (people.churn_date IS NULL OR people.churn_date >= DATE '2026-06-01') THEN people.id
  END) AS value
FROM customers AS people
GROUP BY people.region
