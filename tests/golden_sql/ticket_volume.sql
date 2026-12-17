-- Tickets opened in August 2026, counted from the raw table.
SELECT
  COUNT(*)::DOUBLE AS numerator,
  1.0 AS denominator,
  COUNT(*)::DOUBLE AS value
FROM tickets AS opened
WHERE opened.opened_at >= TIMESTAMP '2026-08-01 00:00:00'
  AND opened.opened_at < TIMESTAMP '2026-09-01 00:00:00'
