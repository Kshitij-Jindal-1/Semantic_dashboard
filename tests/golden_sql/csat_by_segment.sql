-- August CSAT by customer segment.
SELECT
  people.segment AS segment,
  SUM(CASE WHEN response.score >= 4 THEN 1 ELSE 0 END)::DOUBLE AS numerator,
  COUNT(*)::DOUBLE AS denominator,
  SUM(CASE WHEN response.score >= 4 THEN 1 ELSE 0 END)::DOUBLE / COUNT(*) AS value
FROM surveys AS response
JOIN customers AS people ON people.id = response.customer_id
WHERE response.type = 'csat'
  AND response.score IS NOT NULL
  AND response.sent_at >= TIMESTAMP '2026-08-01 00:00:00'
  AND response.sent_at < TIMESTAMP '2026-09-01 00:00:00'
GROUP BY people.segment
