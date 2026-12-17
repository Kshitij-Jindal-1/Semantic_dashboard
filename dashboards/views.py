"""Session pages. The signed-in user is the only identity the compiler sees."""

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from agent.fake import suggestions
from agent.loop import answer, mode_label
from data.checks import run_checks
from data.generate import generate
from semantic.access import USERS
from semantic.schema import QueryError

from dashboards.models import Dashboard
from dashboards.services import (
    apply_patch,
    catalog_for,
    chart_specs,
    render_dashboard,
    undo as undo_spec,
    warehouse_path,
)


def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("home")
    error = ""
    if request.method == "POST":
        user = authenticate(
            request,
            username=request.POST.get("username", ""),
            password=request.POST.get("password", ""),
        )
        if user is None or user.username not in USERS:
            error = "Those credentials were not recognized."
        else:
            login(request, user)
            return redirect("home")
    return render(
        request,
        "dashboards/login.html",
        {"error": error, "usernames": list(USERS), "demo_password": _demo_password()},
    )


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("login")


@login_required
def home(request: HttpRequest) -> HttpResponse:
    return render(request, "dashboards/home.html", _context(request))


@login_required
@require_POST
def patch(request: HttpRequest) -> HttpResponse:
    dashboard = _dashboard(request)
    try:
        apply_patch(dashboard, USERS[request.user.username], request.POST)
    except QueryError as exc:
        context = _context(request)
        context["form_error"] = str(exc)
        return render(request, "dashboards/home.html", context, status=400)
    return redirect("home")


@login_required
@require_POST
def undo(request: HttpRequest) -> HttpResponse:
    dashboard = _dashboard(request)
    try:
        undo_spec(dashboard)
    except QueryError as exc:
        context = _context(request)
        context["form_error"] = str(exc)
        return render(request, "dashboards/home.html", context, status=400)
    return redirect("home")


@login_required
@require_POST
def chat(request: HttpRequest) -> HttpResponse:
    message = request.POST.get("message", "").strip()
    principal = USERS[request.user.username]
    dashboard = _dashboard(request)
    path = warehouse_path()
    if not path.exists():
        generate(path)

    def apply_edit(payload: dict) -> None:
        apply_patch(dashboard, principal, payload)

    if message:
        result = answer(message, principal, path, apply_edit)
        request.session["chat_reply"] = result.text
        request.session["chat_options"] = result.options
    return redirect("home")


def _dashboard(request: HttpRequest) -> Dashboard:
    dashboard, _created = Dashboard.objects.get_or_create(
        user=request.user,
        defaults={"title": "Dashboard", "spec": []},
    )
    return dashboard


def _context(request: HttpRequest) -> dict:
    principal = USERS[request.user.username]
    dashboard = _dashboard(request)
    path = warehouse_path()
    if not path.exists():
        generate(path)
    rendered = render_dashboard(dashboard, principal)
    return {
        "dashboard": dashboard,
        "principal": principal,
        "checks": run_checks(path),
        "widgets": rendered,
        "charts": chart_specs(rendered, dashboard.spec),
        "catalog": catalog_for(principal),
        "chat_note": mode_label(),
        "chat_reply": request.session.get("chat_reply", ""),
        "chat_options": request.session.get("chat_options", []),
        "suggestions": suggestions(principal),
        "form_error": "",
    }


def _demo_password() -> str:
    import os

    return os.environ.get("DEMO_PASSWORD", "demo-pass-2026")
