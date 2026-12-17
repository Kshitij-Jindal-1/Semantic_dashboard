-- August CSAT: scores of 4 or 5 over every non-null CSAT score.
SELECT
  SUM(CASE WHEN response.score >= 4 THEN 1 ELSE 0 END)::DOUBLE AS numerator,
  COUNT(*)::DOUBLE AS denominator,
  SUM(CASE WHEN response.score >= 4 THEN 1 ELSE 0 END)::DOUBLE / COUNT(*) AS value
FROM surveys AS response
WHERE response.type = 'csat'
  AND response.score IS NOT NULL
  AND response.sent_at >= TIMESTAMP '2026-08-01 00:00:00'
  AND response.sent_at < TIMESTAMP '2026-09-01 00:00:00'
