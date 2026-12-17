-- August resolution hours split by priority.
SELECT
  resolved.priority AS priority,
  SUM(EXTRACT(EPOCH FROM (resolved.resolved_at - resolved.opened_at))) / 3600.0 AS numerator,
  COUNT(*)::DOUBLE AS denominator,
  (SUM(EXTRACT(EPOCH FROM (resolved.resolved_at - resolved.opened_at))) / 3600.0) / COUNT(*) AS value
FROM tickets AS resolved
WHERE resolved.resolved_at IS NOT NULL
  AND resolved.resolved_at >= TIMESTAMP '2026-08-01 00:00:00'
  AND resolved.resolved_at < TIMESTAMP '2026-09-01 00:00:00'
GROUP BY resolved.priority
