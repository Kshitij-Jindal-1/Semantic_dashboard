import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from data.generate import generate
from dashboards.models import Dashboard
from dashboards.services import warehouse_path
from dashboards.specs import DASHBOARDS


class Command(BaseCommand):
    help = "Create the three demo users, their dashboards, and the warehouse if it is missing."

    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD", "demo-pass-2026")
        path = warehouse_path()
        if not path.exists():
            self.stdout.write("Building the synthetic warehouse.")
            generate(path)
        for username, (title, spec) in DASHBOARDS.items():
            user, _created = User.objects.get_or_create(username=username)
            user.set_password(password)
            user.save()
            dashboard, _created = Dashboard.objects.update_or_create(
                user=user,
                defaults={"title": title, "spec": spec},
            )
            dashboard.versions.all().delete()
            self.stdout.write(f"Ready: {username}")
