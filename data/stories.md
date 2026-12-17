# Planted stories

The warehouse is synthetic. Seed 699. The as-of date is 2026-12-01, so the last closed month is 2026-11. These numbers were measured with SQL against the raw tables before the driver code existed.

## West SLA mix shift

Tickets opened in the West. Within each priority, the breach rate is the same in August 2026 and October 2026 (low 5%, normal 10%, high 40%, urgent 60%). October contains many more high and urgent tickets, so the overall breach rate rises. That rise is mix.

- west_sla_2026_08: 0.181818181818
- west_sla_2026_10: 0.365
- west_high_urgent_share_2026_08: 0.272727272727
- west_high_urgent_share_2026_10: 0.7
- west_tickets_2026_08: 220
- west_breaches_2026_08: 40
- west_tickets_2026_10: 200
- west_breaches_2026_10: 73

## Enterprise CSAT rate drop

East CSAT responses in June 2026 and September 2026. Each segment has 40 scored responses in both months, so the mix does not move. Enterprise scores fall from 34/40 to 14/40. The other segments stay at 32/40.

- east_csat_2026_06: 0.816666666667
- east_csat_2026_09: 0.65
- east_enterprise_csat_2026_06: 0.85
- east_enterprise_csat_2026_09: 0.35
- east_segment_responses: 40

## Plan MRR

Starter customers: 120 people, half of them churn on 2026-06-15, so July no longer includes them. Growth MRR per customer steps from 100 to 160 in July 2026. Scale stays put. This is a total, not a rate.

- starter_mrr_2026_04: 6000
- starter_mrr_2026_07: 3000
- growth_mrr_2026_04: 12000
- growth_mrr_2026_07: 19200
- scale_mrr_2026_04: 24000
- scale_mrr_2026_07: 24000

## Fingerprint

sha256: f576d52bfbc72e39552e0b51177d896e717f85190f5a62d63702b1185e1ba638
