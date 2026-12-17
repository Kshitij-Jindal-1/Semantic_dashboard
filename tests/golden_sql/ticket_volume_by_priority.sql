-- August 2026 ticket counts split by priority. Grouped columns are named.
SELECT
  opened.priority AS priority,
  COUNT(*)::DOUBLE AS numerator,
  1.0 AS denominator,
  COUNT(*)::DOUBLE AS value
FROM tickets AS opened
WHERE opened.opened_at >= TIMESTAMP '2026-08-01 00:00:00'
  AND opened.opened_at < TIMESTAMP '2026-09-01 00:00:00'
GROUP BY opened.priority
