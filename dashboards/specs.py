"""Saved dashboards for the three demo roles. Specs do not store a region."""

SUPPORT_SPEC = [
    {
        "id": "opened-tickets",
        "type": "kpi",
        "title": "Opened tickets",
        "query": {
            "metric": "ticket_volume",
            "dimensions": [],
            "filters": [],
            "from": "2026-08",
            "to": "2026-08",
        },
    },
    {
        "id": "sla-trend",
        "type": "line",
        "title": "SLA trend",
        "query": {
            "metric": "sla_breach_rate",
            "dimensions": ["month"],
            "filters": [],
            "from": "2026-08",
            "to": "2026-10",
        },
    },
    {
        "id": "tickets-by-priority",
        "type": "bar",
        "title": "Tickets by priority",
        "query": {
            "metric": "ticket_volume",
            "dimensions": ["priority"],
            "filters": [],
            "from": "2026-10",
            "to": "2026-10",
        },
    },
    {
        "id": "tickets-by-category",
        "type": "table",
        "title": "Tickets by category",
        "query": {
            "metric": "ticket_volume",
            "dimensions": ["category"],
            "filters": [],
            "from": "2026-10",
            "to": "2026-10",
        },
    },
    {
        "id": "west-sla",
        "type": "driver",
        "title": "West SLA",
        "breakdown_dimension": "priority",
        "period_a": "2026-08",
        "period_b": "2026-10",
        "query": {
            "metric": "sla_breach_rate",
            "dimensions": ["priority"],
            "filters": [],
            "from": "2026-10",
            "to": "2026-10",
        },
    },
]

CS_SPEC = [
    {
        "id": "csat-now",
        "type": "kpi",
        "title": "CSAT",
        "query": {"metric": "csat", "dimensions": [], "filters": [], "from": "2026-09", "to": "2026-09"},
    },
    {
        "id": "nps-trend",
        "type": "line",
        "title": "NPS trend",
        "query": {
            "metric": "nps",
            "dimensions": ["month"],
            "filters": [],
            "from": "2026-06",
            "to": "2026-09",
        },
    },
    {
        "id": "enterprise-csat",
        "type": "driver",
        "title": "Enterprise CSAT",
        "breakdown_dimension": "segment",
        "period_a": "2026-06",
        "period_b": "2026-09",
        "query": {
            "metric": "csat",
            "dimensions": ["segment"],
            "filters": [],
            "from": "2026-09",
            "to": "2026-09",
        },
    },
]

FINANCE_SPEC = [
    {
        "id": "mrr-now",
        "type": "kpi",
        "title": "MRR",
        "query": {"metric": "mrr", "dimensions": [], "filters": [], "from": "2026-07", "to": "2026-07"},
    },
    {
        "id": "mrr-by-plan",
        "type": "bar",
        "title": "MRR by plan",
        "query": {
            "metric": "mrr",
            "dimensions": ["plan"],
            "filters": [],
            "from": "2026-07",
            "to": "2026-07",
        },
    },
    {
        "id": "plan-mrr",
        "type": "driver",
        "title": "Plan MRR",
        "breakdown_dimension": "plan",
        "period_a": "2026-04",
        "period_b": "2026-07",
        "query": {
            "metric": "mrr",
            "dimensions": ["plan"],
            "filters": [],
            "from": "2026-07",
            "to": "2026-07",
        },
    },
]

DASHBOARDS = {
    "support.west": ("West support", SUPPORT_SPEC),
    "cs.east": ("East success", CS_SPEC),
    "finance": ("Finance", FINANCE_SPEC),
}
