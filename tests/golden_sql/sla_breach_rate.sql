-- August tickets whose deadline is before 2026-12-01, and the share that missed it.
SELECT
  SUM(CASE
        WHEN opened.resolved_at IS NULL
          OR opened.resolved_at > opened.opened_at + opened.sla_hours * INTERVAL 1 HOUR
        THEN 1 ELSE 0
      END)::DOUBLE AS numerator,
  COUNT(*)::DOUBLE AS denominator,
  SUM(CASE
        WHEN opened.resolved_at IS NULL
          OR opened.resolved_at > opened.opened_at + opened.sla_hours * INTERVAL 1 HOUR
        THEN 1 ELSE 0
      END)::DOUBLE / COUNT(*) AS value
FROM tickets AS opened
WHERE opened.opened_at >= TIMESTAMP '2026-08-01 00:00:00'
  AND opened.opened_at < TIMESTAMP '2026-09-01 00:00:00'
  AND opened.opened_at + opened.sla_hours * INTERVAL 1 HOUR < TIMESTAMP '2026-12-01 00:00:00'
