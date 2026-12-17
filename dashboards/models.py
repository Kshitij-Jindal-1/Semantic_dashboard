from django.conf import settings
from django.db import models


class Dashboard(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    spec = models.JSONField(default=list)

    def __str__(self) -> str:
        return self.title


class DashboardVersion(models.Model):
    dashboard = models.ForeignKey(Dashboard, on_delete=models.CASCADE, related_name="versions")
    title = models.CharField(max_length=200)
    spec = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
