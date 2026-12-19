from unittest.mock import patch

import pytz

from django.core.cache import cache
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.utils.timezone import now

from app_utils.testdata_factories import UserFactory, UserMainFactory

from taskmonitor import views
from taskmonitor.models import TaskLog
from taskmonitor.tests.factories import TaskLogFactory

MODULE_PATH = "taskmonitor.views"


def _format_dt(my_dt) -> str:
    """Format datetime into a format with a special timezone offset,
    which strtime() does not support.
    """
    offset = pytz.utc.utcoffset(my_dt).total_seconds()
    sign = "+" if offset >= 0 else "-"
    hours = int(offset / 3600)
    minutes = int(offset / 60)
    offset_str = f"{sign}{hours:02}:{minutes:02}"
    return my_dt.strftime("%Y-%m-%d %H:%M:%S.%f") + offset_str


def _streaming_content_to_string(response):
    content = b"".join(response.streaming_content)
    return content.decode("utf-8")


class TestCsvViews(TestCase):
    def setUp(self) -> None:
        self.request_factory = RequestFactory()

    def test_should_export_data_to_csv(self):
        # given
        user = UserFactory(is_staff=True, permissions=["taskmonitor.view_tasklog"])
        request = self.request_factory.get(
            reverse("taskmonitor:admin_taskmonitor_download_csv")
        )
        request.user = user
        self.maxDiff = None
        # when
        TaskLogFactory(state=TaskLog.State.SUCCESS)
        TaskLogFactory(state=TaskLog.State.RETRY)
        TaskLogFactory(state=TaskLog.State.FAILURE)
        for _ in range(50):
            TaskLogFactory()
        response = views.admin_taskmonitor_download_csv(request)
        # then
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "text/csv")
        content = _streaming_content_to_string(response)
        lines = content.splitlines()
        lines.reverse()
        self.assertEqual(
            lines.pop(),
            "id;app_name;exception;parent_id;priority;retries;received;runtime;started;state;"
            "task_id;task_name;timestamp",
        )
        for entry in TaskLog.objects.order_by("pk"):
            values = lines.pop().split(";")
            self.assertEqual(len(values), 13)
            self.assertEqual(values[0], str(entry.pk))
            self.assertEqual(values[1], entry.app_name)
            self.assertEqual(values[2], "" if not entry.exception else entry.exception)
            self.assertEqual(values[3], "" if not entry.parent_id else entry.parent_id)
            self.assertEqual(values[4], str(entry.priority))
            self.assertEqual(values[5], str(entry.retries))
            self.assertEqual(values[6], _format_dt(entry.received))
            self.assertEqual(values[7], str(entry.runtime))
            self.assertEqual(values[8], _format_dt(entry.started))
            self.assertEqual(values[9], entry.get_state_display())
            self.assertEqual(values[10], str(entry.task_id))
            self.assertEqual(values[11], entry.task_name)
            self.assertEqual(values[12], _format_dt(entry.timestamp))


@patch(MODULE_PATH + ".cached_reports.report", spec=True)
class TestAdminUi(TestCase):
    def setUp(self) -> None:
        self.request_factory = RequestFactory()
        cache.clear()

    def test_should_open_reports_view(self, mock_report):
        # given
        mock_report.return_value.data.return_value = {
            "total_runs": 1,
            "total_runtime": 1,
            "oldest_date": now(),
            "newest_date": now(),
        }
        TaskLogFactory()
        user = UserFactory(is_staff=True, permissions=["taskmonitor.view_taskreport"])
        request = self.request_factory.get(
            reverse("taskmonitor:admin_taskmonitor_reports")
        )
        request.user = user
        # when
        response = views.admin_taskmonitor_reports(request)
        # then
        self.assertEqual(response.status_code, 200)


@patch(MODULE_PATH + ".celery_queues", spec=True)
class TestQueuedTaskPurge(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.url = reverse("taskmonitor:admin_queued_task_purge")
        cls.user = UserMainFactory(is_staff=True)
        cls.user_with_permission = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.delete_queuedtask"]
        )

    def test_should_purge_queue(self, mock_celery_queues):
        # given
        mock_celery_queues.queue_length.return_value = 3
        self.client.force_login(self.user_with_permission)
        # when
        response = self.client.post(self.url)
        # then
        self.assertRedirects(
            response,
            reverse("admin:taskmonitor_queuedtask_changelist"),
            fetch_redirect_response=False,
        )
        mock_celery_queues.clear_tasks.assert_called_once_with()

    def test_should_not_purge_queue_without_permission(self, mock_celery_queues):
        # given
        mock_celery_queues.queue_length.return_value = 3
        self.client.force_login(self.user)
        # when
        response = self.client.post(self.url)
        # then
        self.assertEqual(response.status_code, 403)
        mock_celery_queues.clear_tasks.assert_not_called()

    def test_should_not_purge_queue_on_get(self, mock_celery_queues):
        # given
        mock_celery_queues.queue_length.return_value = 3
        self.client.force_login(self.user_with_permission)
        # when
        response = self.client.get(self.url)
        # then
        self.assertEqual(response.status_code, 405)
        mock_celery_queues.clear_tasks.assert_not_called()

    def test_should_not_purge_queue_without_csrf_token(self, mock_celery_queues):
        # given
        mock_celery_queues.queue_length.return_value = 3
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user_with_permission)
        # when
        response = client.post(self.url)
        # then
        self.assertEqual(response.status_code, 403)
        mock_celery_queues.clear_tasks.assert_not_called()


class TestQueuedTaskPurgeButton(TestCase):
    def setUp(self) -> None:
        patcher = patch("taskmonitor.core.celery_queues.queue_length", return_value=0)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch("taskmonitor.core.celery_queues.fetch_tasks", return_value=[])
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_should_show_button_with_permission(self):
        # given
        user = UserMainFactory(
            is_staff=True,
            permissions=[
                "taskmonitor.view_queuedtask",
                "taskmonitor.delete_queuedtask",
            ],
        )
        self.client.force_login(user)
        # when
        response = self.client.get(reverse("admin:taskmonitor_queuedtask_changelist"))
        # then
        self.assertContains(response, reverse("taskmonitor:admin_queued_task_purge"))

    def test_should_not_show_button_without_permission(self):
        # given
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_queuedtask"]
        )
        self.client.force_login(user)
        # when
        response = self.client.get(reverse("admin:taskmonitor_queuedtask_changelist"))
        # then
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("taskmonitor:admin_queued_task_purge"))


class TestCsvDownloadPermission(TestCase):
    def test_should_allow_download_with_permission(self):
        # given
        user = UserMainFactory(is_staff=True, permissions=["taskmonitor.view_tasklog"])
        self.client.force_login(user)
        # when
        response = self.client.get(
            reverse("taskmonitor:admin_taskmonitor_download_csv")
        )
        # then
        self.assertEqual(response.status_code, 200)

    def test_should_not_allow_download_without_permission(self):
        # given
        user = UserMainFactory(is_staff=True)
        self.client.force_login(user)
        # when
        response = self.client.get(
            reverse("taskmonitor:admin_taskmonitor_download_csv")
        )
        # then
        self.assertEqual(response.status_code, 403)


@patch(MODULE_PATH + ".tasks.refresh_cached_data", spec=True)
@patch(MODULE_PATH + ".cached_reports", spec=True)
class TestReportsPermission(TestCase):
    def _setup_reports(self, mock_cached_reports):
        mock_cached_reports.report.return_value.data.return_value = {
            "total_runs": 1,
            "oldest_date": now(),
            "newest_date": now(),
        }
        mock_cached_reports.report.return_value.last_update_at.return_value = now()
        mock_cached_reports.report_data.return_value = []

    def test_should_open_reports_page_with_permission(
        self, mock_cached_reports, mock_refresh_cached_data
    ):
        # given
        self._setup_reports(mock_cached_reports)
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_taskreport"]
        )
        self.client.force_login(user)
        # when
        response = self.client.get(reverse("taskmonitor:admin_taskmonitor_reports"))
        # then
        self.assertEqual(response.status_code, 200)

    def test_should_show_admin_menu_and_sidebar(
        self, mock_cached_reports, mock_refresh_cached_data
    ):
        # given
        self._setup_reports(mock_cached_reports)
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_taskreport"]
        )
        self.client.force_login(user)
        cases = [
            ("admin_taskmonitor_reports", []),
            ("admin_taskmonitor_report_debug", ["tasks_basics"]),
        ]
        for name, args in cases:
            with self.subTest(view=name):
                # when
                response = self.client.get(reverse(f"taskmonitor:{name}", args=args))
                # then
                self.assertContains(response, 'class="theme-toggle"')
                self.assertContains(response, 'id="nav-sidebar"')

    def test_should_recalculate_reports_with_permission(
        self, mock_cached_reports, mock_refresh_cached_data
    ):
        # given
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_taskreport"]
        )
        self.client.force_login(user)
        # when
        response = self.client.post(
            reverse("taskmonitor:admin_taskmonitor_reports_recalculation")
        )
        # then
        self.assertEqual(response.status_code, 302)
        mock_refresh_cached_data.apply_async.assert_called_once()

    def test_should_clear_reports_cache_with_permission(
        self, mock_cached_reports, mock_refresh_cached_data
    ):
        # given
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_taskreport"]
        )
        self.client.force_login(user)
        # when
        response = self.client.post(
            reverse("taskmonitor:admin_taskmonitor_reports_clear_cache")
        )
        # then
        self.assertEqual(response.status_code, 302)
        mock_cached_reports.clear_cache.assert_called_once_with()

    def test_should_not_recalculate_or_clear_cache_via_get(
        self, mock_cached_reports, mock_refresh_cached_data
    ):
        # given
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_taskreport"]
        )
        self.client.force_login(user)
        for name in (
            "admin_taskmonitor_reports_recalculation",
            "admin_taskmonitor_reports_clear_cache",
        ):
            with self.subTest(view=name):
                # when
                response = self.client.get(reverse(f"taskmonitor:{name}"))
                # then
                self.assertEqual(response.status_code, 405)
        mock_refresh_cached_data.apply_async.assert_not_called()
        mock_cached_reports.clear_cache.assert_not_called()

    def test_should_show_task_logs_button_with_permission(
        self, mock_cached_reports, mock_refresh_cached_data
    ):
        # given
        self._setup_reports(mock_cached_reports)
        user = UserMainFactory(
            is_staff=True,
            permissions=["taskmonitor.view_tasklog", "taskmonitor.view_taskreport"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get(reverse("taskmonitor:admin_taskmonitor_reports"))
        # then
        self.assertContains(response, 'value="Task Logs"')

    def test_should_not_show_task_logs_button_without_permission(
        self, mock_cached_reports, mock_refresh_cached_data
    ):
        # given
        self._setup_reports(mock_cached_reports)
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_taskreport"]
        )
        self.client.force_login(user)
        # when
        response = self.client.get(reverse("taskmonitor:admin_taskmonitor_reports"))
        # then
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'value="Task Logs"')

    def test_should_not_allow_access_without_permission(
        self, mock_cached_reports, mock_refresh_cached_data
    ):
        self._setup_reports(mock_cached_reports)
        user = UserMainFactory(is_staff=True, permissions=["taskmonitor.view_tasklog"])
        self.client.force_login(user)
        cases = [
            ("admin_taskmonitor_reports", []),
            ("admin_taskmonitor_reports_clear_cache", []),
            ("admin_taskmonitor_reports_recalculation", []),
            ("admin_taskmonitor_report_json", ["tasks_basics"]),
            ("admin_taskmonitor_report_html", ["tasks_basics"]),
            ("admin_taskmonitor_report_debug", ["tasks_basics"]),
        ]
        for name, args in cases:
            with self.subTest(view=name):
                # when
                response = self.client.get(reverse(f"taskmonitor:{name}", args=args))
                # then
                self.assertEqual(response.status_code, 403)
        mock_cached_reports.report_data.assert_not_called()
        mock_cached_reports.clear_cache.assert_not_called()
        mock_refresh_cached_data.apply_async.assert_not_called()


class TestReportsButton(TestCase):
    def test_should_show_button_with_permission(self):
        # given
        user = UserMainFactory(
            is_staff=True,
            permissions=["taskmonitor.view_tasklog", "taskmonitor.view_taskreport"],
        )
        self.client.force_login(user)
        # when
        response = self.client.get(reverse("admin:taskmonitor_tasklog_changelist"))
        # then
        self.assertContains(response, reverse("taskmonitor:admin_taskmonitor_reports"))

    def test_should_not_show_button_without_permission(self):
        # given
        user = UserMainFactory(is_staff=True, permissions=["taskmonitor.view_tasklog"])
        self.client.force_login(user)
        # when
        response = self.client.get(reverse("admin:taskmonitor_tasklog_changelist"))
        # then
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(
            response, reverse("taskmonitor:admin_taskmonitor_reports")
        )


@patch(MODULE_PATH + ".TaskStatistic", spec=True)
@patch(MODULE_PATH + ".celery_queues", spec=True)
class TestClearCachePermission(TestCase):
    def test_should_clear_queued_tasks_cache_with_permission(
        self, mock_celery_queues, mock_TaskStatistic
    ):
        # given
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_queuedtask"]
        )
        self.client.force_login(user)
        # when
        response = self.client.post(
            reverse("taskmonitor:admin_queued_task_clear_cache")
        )
        # then
        self.assertEqual(response.status_code, 302)
        mock_celery_queues.tasks_cache.clear.assert_called_once_with()

    def test_should_clear_statistics_cache_with_permission(
        self, mock_celery_queues, mock_TaskStatistic
    ):
        # given
        user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_taskstatistic"]
        )
        self.client.force_login(user)
        # when
        response = self.client.post(
            reverse("taskmonitor:admin_taskmonitor_statistics_clear_cache")
        )
        # then
        self.assertEqual(response.status_code, 302)
        mock_TaskStatistic.objects.clear_cache.assert_called_once_with()

    def test_should_not_clear_caches_via_get(
        self, mock_celery_queues, mock_TaskStatistic
    ):
        # given
        user = UserMainFactory(
            is_staff=True,
            permissions=[
                "taskmonitor.view_queuedtask",
                "taskmonitor.view_taskstatistic",
            ],
        )
        self.client.force_login(user)
        for name in (
            "admin_queued_task_clear_cache",
            "admin_taskmonitor_statistics_clear_cache",
        ):
            with self.subTest(view=name):
                # when
                response = self.client.get(reverse(f"taskmonitor:{name}"))
                # then
                self.assertEqual(response.status_code, 405)
        mock_celery_queues.tasks_cache.clear.assert_not_called()
        mock_TaskStatistic.objects.clear_cache.assert_not_called()

    def test_should_not_clear_caches_without_permission(
        self, mock_celery_queues, mock_TaskStatistic
    ):
        self.client.force_login(UserMainFactory(is_staff=True))
        for name in (
            "admin_queued_task_clear_cache",
            "admin_taskmonitor_statistics_clear_cache",
        ):
            with self.subTest(view=name):
                # when
                response = self.client.get(reverse(f"taskmonitor:{name}"))
                # then
                self.assertEqual(response.status_code, 403)
        mock_celery_queues.tasks_cache.clear.assert_not_called()
        mock_TaskStatistic.objects.clear_cache.assert_not_called()
