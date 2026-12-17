-- May 2026 recurring revenue, summed from subscription rows.
SELECT
  SUM(payment.mrr)::DOUBLE AS numerator,
  1.0 AS denominator,
  SUM(payment.mrr)::DOUBLE AS value
FROM subscriptions AS payment
WHERE payment.month >= DATE '2026-05-01'
  AND payment.month < DATE '2026-06-01'
