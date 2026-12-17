"""The signed-in dashboard recompiles every widget for the session user."""

from pathlib import Path

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client

from data.generate import generate
from dashboards.models import Dashboard

pytestmark = pytest.mark.django_db


@pytest.fixture(scope="module")
def warehouse_file(tmp_path_factory):
    path = tmp_path_factory.mktemp("dashboard") / "warehouse.duckdb"
    generate(path)
    return path


@pytest.fixture
def ready(warehouse_file, settings, db):
    settings.WAREHOUSE_PATH = warehouse_file
    call_command("seed_demo")
    return warehouse_file


def test_anonymous_visitors_are_sent_to_login():
    response = Client().get("/")
    assert response.status_code == 302
    assert "/login/" in response.url


def test_login_lists_demo_users(ready):
    response = Client().get("/login/")
    body = response.content.decode()
    assert "support.west" in body
    assert "cs.east" in body
    assert "finance" in body
    assert "demo-pass-2026" in body


def test_each_role_sees_its_own_dashboard(ready):
    support = Client()
    finance = Client()
    cs_client = Client()
    assert support.login(username="support.west", password="demo-pass-2026")
    assert finance.login(username="finance", password="demo-pass-2026")
    assert cs_client.login(username="cs.east", password="demo-pass-2026")

    support_page = support.get("/").content.decode()
    finance_page = finance.get("/").content.decode()
    cs_page = cs_client.get("/").content.decode()

    assert 'data-metric="ticket_volume">220' in support_page
    assert "<h3>West SLA</h3>" in support_page
    assert "mix contributed more than rate" in support_page
    assert "<th>Priority</th>" in support_page
    assert 'data-access="c.region = ?"' in support_page
    assert "<h3>Plan MRR</h3>" not in support_page

    assert "<h3>Plan MRR</h3>" in finance_page
    assert "growth contributed 7200" in finance_page
    assert "<th>Plan</th>" in finance_page
    assert 'data-access="TRUE"' in finance_page
    assert "<h3>West SLA</h3>" not in finance_page

    assert "<h3>Enterprise CSAT</h3>" in cs_page
    assert "rate contributed more than mix" in cs_page
    assert 'data-access="c.region = ?"' in cs_page
    assert "Intentional coverage gap" in support_page


def test_finance_cannot_save_a_hidden_metric(ready):
    client = Client()
    client.login(username="finance", password="demo-pass-2026")
    before = Dashboard.objects.get(user__username="finance").spec
    response = client.post(
        "/patch/",
        {
            "op": "add",
            "widget_id": "leak",
            "type": "kpi",
            "title": "Tickets",
            "metric": "ticket_volume",
            "dimensions": "",
            "from": "2026-08",
            "to": "2026-08",
        },
    )
    after = Dashboard.objects.get(user__username="finance").spec
    assert response.status_code == 400
    assert after == before
    assert "not available" in response.content.decode()


def test_reloading_another_roles_widget_shows_an_error_not_rows(ready):
    client = Client()
    client.login(username="finance", password="demo-pass-2026")
    dashboard = Dashboard.objects.get(user__username="finance")
    dashboard.spec = [
        {
            "id": "leak",
            "type": "kpi",
            "title": "Tickets",
            "query": {
                "metric": "ticket_volume",
                "dimensions": [],
                "filters": [],
                "from": "2026-08",
                "to": "2026-08",
            },
        }
    ]
    dashboard.save()
    body = client.get("/").content.decode()
    assert "not available" in body
    assert 'data-metric="ticket_volume"' not in body


def test_remove_and_undo(ready):
    client = Client()
    client.login(username="support.west", password="demo-pass-2026")
    assert "<h3>West SLA</h3>" in client.get("/").content.decode()
    removed = client.post("/patch/", {"op": "remove", "widget_id": "west-sla"}, follow=True)
    assert "<h3>West SLA</h3>" not in removed.content.decode()
    restored = client.post("/undo/", follow=True)
    assert "<h3>West SLA</h3>" in restored.content.decode()


def test_chat_answers_from_the_warehouse(ready):
    client = Client()
    client.login(username="support.west", password="demo-pass-2026")
    before = list(Dashboard.objects.get(user__username="support.west").spec)
    refused = client.post(
        "/chat/",
        {"message": "SLA became 99% because of the East"},
        follow=True,
    )
    refused_body = refused.content.decode()
    assert "99" not in refused_body
    assert "outside this role" in refused_body
    assert list(Dashboard.objects.get(user__username="support.west").spec) == before

    answered = client.post(
        "/chat/",
        {"message": "Why did the West SLA breach rate change?"},
        follow=True,
    )
    body = answered.content.decode()
    assert "mix contributed more than rate" in body
    assert "Offline answers" in body

    added = client.post("/chat/", {"message": "Add an SLA line"}, follow=True)
    assert "<h3>SLA trend from chat</h3>" in added.content.decode()


def test_views_do_not_read_a_user_from_the_query_string():
    source = Path("dashboards/views.py").read_text(encoding="utf-8")
    assert 'request.GET["user"]' not in source
    assert 'request.GET.get("user"' not in source
    assert "request.GET.get('user'" not in source


def test_posting_another_username_does_not_switch_dashboards(ready):
    support = Client()
    finance = Client()
    support.login(username="support.west", password="demo-pass-2026")
    finance.login(username="finance", password="demo-pass-2026")
    support.post("/patch/", {"op": "remove", "widget_id": "plan-mrr", "user": "finance"})
    finance_page = finance.get("/").content.decode()
    assert "<h3>Plan MRR</h3>" in finance_page
    assert User.objects.get(username="finance").username == "finance"
