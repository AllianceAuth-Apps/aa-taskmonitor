"""App configuration for Task Monitor."""

from django.apps import AppConfig

from taskmonitor import __title__, __version__


class TaskMonitorConfig(AppConfig):
    """App config for Task Monitor."""

    name = "taskmonitor"
    label = "taskmonitor"
    default_auto_field = "django.db.models.BigAutoField"
    verbose_name = f"{__title__} v{__version__}"

    def ready(self):
        """Connect the Celery signal handlers."""
        import taskmonitor.signals  # noqa: F401
