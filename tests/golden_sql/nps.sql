-- August NPS: promoters minus detractors, over every non-null NPS response.
SELECT
  SUM(CASE
        WHEN response.score >= 9 THEN 1
        WHEN response.score <= 6 THEN -1
        ELSE 0
      END)::DOUBLE AS numerator,
  COUNT(*)::DOUBLE AS denominator,
  SUM(CASE
        WHEN response.score >= 9 THEN 1
        WHEN response.score <= 6 THEN -1
        ELSE 0
      END)::DOUBLE / COUNT(*) AS value
FROM surveys AS response
WHERE response.type = 'nps'
  AND response.score IS NOT NULL
  AND response.sent_at >= TIMESTAMP '2026-08-01 00:00:00'
  AND response.sent_at < TIMESTAMP '2026-09-01 00:00:00'
