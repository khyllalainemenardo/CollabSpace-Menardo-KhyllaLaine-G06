from django.test import TestCase

# Create your tests here.
from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from .models import Project, Task

PASSWORD = "TestPass!234"


class ProjectTaskTests(TestCase):
    def setUp(self):
        self.leader = User.objects.create_user("leader", "leader@test.com", PASSWORD, role="LEADER")
        self.other_leader = User.objects.create_user("leader2", "leader2@test.com", PASSWORD, role="LEADER")
        self.member = User.objects.create_user("member", "member@test.com", PASSWORD, role="MEMBER")
        self.outsider = User.objects.create_user("outsider", "outsider@test.com", PASSWORD, role="MEMBER")

        self.project = Project.objects.create(name="Website", owner=self.leader)
        self.project.members.add(self.member)
        self.task = Task.objects.create(
            project=self.project, title="Design page", assigned_to=self.member, created_by=self.leader
        )

    def login(self, user):
        self.client.login(username=user.username, password=PASSWORD)

    # ---------- Dashboards ----------

    def test_member_dashboard_lists_own_tasks(self):
        self.login(self.member)
        response = self.client.get(reverse("accounts:member_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Design page")
        self.assertContains(response, "Website")

    def test_leader_dashboard_shows_task_progress(self):
        Task.objects.create(project=self.project, title="Write copy", status="DONE", created_by=self.leader)
        self.login(self.leader)
        response = self.client.get(reverse("accounts:leader_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["projects"][0].done_tasks, 1)
        self.assertEqual(response.context["projects"][0].total_tasks, 2)

    # ---------- Valid input ----------

    def test_leader_can_create_project(self):
        self.login(self.leader)
        response = self.client.post(reverse("projects:project_create"),
                                    {"name": "Mobile App", "members": [self.member.pk]})
        project = Project.objects.get(name="Mobile App")
        self.assertRedirects(response, reverse("projects:project_detail", args=[project.pk]))
        self.assertEqual(project.owner, self.leader)
        self.assertIn(self.member, project.members.all())

    def test_leader_can_create_task(self):
        self.login(self.leader)
        response = self.client.post(reverse("projects:task_create", args=[self.project.pk]), {
            "title": "Write content", "status": "TODO",
            "due_date": (date.today() + timedelta(days=3)).isoformat(),
            "assigned_to": self.member.pk,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Task.objects.filter(title="Write content", created_by=self.leader).exists())

    # ---------- Invalid input ----------

    def test_project_name_is_required(self):
        self.login(self.leader)
        response = self.client.post(reverse("projects:project_create"), {"name": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.")
        self.assertEqual(Project.objects.count(), 1)

    def test_duplicate_project_name_rejected(self):
        self.login(self.leader)
        response = self.client.post(reverse("projects:project_create"), {"name": "website"})
        self.assertContains(response, "You already have a project with this name.")
        self.assertEqual(Project.objects.count(), 1)

    def test_task_due_date_in_past_rejected(self):
        self.login(self.leader)
        response = self.client.post(reverse("projects:task_create", args=[self.project.pk]), {
            "title": "Old task", "status": "TODO",
            "due_date": (date.today() - timedelta(days=1)).isoformat(),
        })
        self.assertContains(response, "Due date cannot be in the past.")
        self.assertFalse(Task.objects.filter(title="Old task").exists())

    def test_task_cannot_be_assigned_to_non_member(self):
        self.login(self.leader)
        response = self.client.post(reverse("projects:task_create", args=[self.project.pk]), {
            "title": "Secret task", "status": "TODO", "assigned_to": self.outsider.pk,
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Task.objects.filter(title="Secret task").exists())

    # ---------- Login required ----------

    def test_login_required_for_projects(self):
        response = self.client.get(reverse("projects:project_list"))
        self.assertRedirects(response, reverse("accounts:login") + "?next=" + reverse("projects:project_list"))

    # ---------- Access control ----------

    def test_member_cannot_create_project(self):
        self.login(self.member)
        response = self.client.post(reverse("projects:project_create"), {"name": "Hacked"})
        self.assertRedirects(response, reverse("accounts:dashboard"), fetch_redirect_response=False)
        self.assertFalse(Project.objects.filter(name="Hacked").exists())

    def test_other_leader_cannot_edit_project(self):
        self.login(self.other_leader)
        response = self.client.post(reverse("projects:project_update", args=[self.project.pk]),
                                    {"name": "Taken over"})
        self.assertEqual(response.status_code, 404)
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Website")

    def test_outsider_cannot_view_project(self):
        self.login(self.outsider)
        response = self.client.get(reverse("projects:project_detail", args=[self.project.pk]))
        self.assertRedirects(response, reverse("projects:project_list"))

    def test_member_can_only_change_status(self):
        self.login(self.member)
        self.client.post(reverse("projects:task_update", args=[self.task.pk]),
                         {"title": "Changed", "status": "IN_PROGRESS"})
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "IN_PROGRESS")
        self.assertEqual(self.task.title, "Design page")

    def test_removed_member_loses_task_access(self):
        # ISS-02: removing a member unassigns their tasks and blocks updates
        self.login(self.leader)
        self.client.post(reverse("projects:project_update", args=[self.project.pk]),
                         {"name": "Website", "members": []})
        self.task.refresh_from_db()
        self.assertIsNone(self.task.assigned_to)

        self.client.logout()
        self.login(self.member)
        self.client.post(reverse("projects:task_update", args=[self.task.pk]), {"status": "DONE"})
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "TODO")

    # ---------- Delete and error pages ----------

    def test_delete_needs_post_confirmation(self):
        self.login(self.leader)
        url = reverse("projects:task_delete", args=[self.task.pk])
        self.client.get(url)
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())
        self.client.post(url)
        self.assertFalse(Task.objects.filter(pk=self.task.pk).exists())

    def test_invalid_id_shows_custom_404(self):
        self.login(self.leader)
        response = self.client.get(reverse("projects:project_detail", args=[9999]))
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")