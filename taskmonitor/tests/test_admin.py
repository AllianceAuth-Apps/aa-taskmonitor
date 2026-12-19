from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.admin.sites import AdminSite
from django.test import TestCase
from django.urls import reverse

from app_utils.testdata_factories import UserMainFactory
from app_utils.testing import NoSocketsTestCase

from taskmonitor import admin
from taskmonitor.models import TaskLog
from taskmonitor.tests.factories import TaskLogFactory


class TestTaskLogAdmin(NoSocketsTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.modeladmin = admin.TaskLogAdmin(model=TaskLog, admin_site=AdminSite())

    def test_should_format_runtime(self):
        # given
        log = TaskLogFactory()
        log.runtime = 0.2
        # when/then
        self.assertEqual(self.modeladmin._runtime(log), "0.2")

    def test_should_handle_no_runtime(self):
        # given
        log = TaskLogFactory()
        log.runtime = None
        # when/then
        self.assertIsNone(self.modeladmin._runtime(log))


class TestTaskLogDeleteAction(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.url = reverse("admin:taskmonitor_tasklog_changelist")
        cls.log_1 = TaskLogFactory()
        cls.log_2 = TaskLogFactory()
        cls.user = UserMainFactory(
            is_staff=True, permissions=["taskmonitor.view_tasklog"]
        )
        cls.user_with_permission = UserMainFactory(
            is_staff=True,
            permissions=["taskmonitor.view_tasklog", "taskmonitor.delete_tasklog"],
        )

    def _post_delete_action(self):
        return self.client.post(
            self.url,
            {"action": "delete_selected_2", ACTION_CHECKBOX_NAME: [self.log_1.pk]},
        )

    def test_should_delete_selected_logs(self):
        # given
        self.client.force_login(self.user_with_permission)
        # when
        self._post_delete_action()
        # then
        self.assertQuerySetEqual(TaskLog.objects.all(), [self.log_2])

    def test_should_not_delete_logs_without_permission(self):
        # given
        self.client.force_login(self.user)
        # when
        self._post_delete_action()
        # then
        self.assertEqual(TaskLog.objects.count(), 2)

    def test_should_not_offer_action_without_permission(self):
        # given
        self.client.force_login(self.user)
        # when
        response = self.client.get(self.url)
        # then
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "delete_selected_2")
