-- May 2026 MRR by plan.
SELECT
  people.plan AS plan,
  SUM(payment.mrr)::DOUBLE AS numerator,
  1.0 AS denominator,
  SUM(payment.mrr)::DOUBLE AS value
FROM subscriptions AS payment
JOIN customers AS people ON people.id = payment.customer_id
WHERE payment.month >= DATE '2026-05-01'
  AND payment.month < DATE '2026-06-01'
GROUP BY people.plan
