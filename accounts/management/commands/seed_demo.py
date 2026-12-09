import datetime
import os

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from projects.models import Project, Task

DEFAULT_PASSWORD = "CollabTest2026!"

USERS = [
    ("leader1", "leader1@collabspace.test", "Lea", "Santos", User.Role.LEADER),
    ("member1", "member1@collabspace.test", "Marco", "Reyes", User.Role.MEMBER),
    ("member2", "member2@collabspace.test", "Mia", "Cruz", User.Role.MEMBER),
]

PROJECTS = [
    ("Capstone Website", "Landing page and documentation site for the capstone project.", [
        ("Draft site map", "DONE", "member1", -5),
        ("Design home page layout", "IN_PROGRESS", "member1", 3),
        ("Write About page content", "TODO", "member2", 7),
        ("Set up contact form", "TODO", None, 10),
    ]),
    ("Research Paper", "Chapter 1 to 3 of the group research paper.", [
        ("Collect related literature", "DONE", "member2", -3),
        ("Write Chapter 1", "IN_PROGRESS", "member2", 5),
        ("Prepare survey questionnaire", "TODO", "member1", 8),
    ]),
]


class Command(BaseCommand):
    help = "Create one test account per role and sample projects/tasks. Safe to run many times."

    @transaction.atomic
    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD", DEFAULT_PASSWORD)
        users = {}
        for username, email, first, last, role in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "first_name": first, "last_name": last, "role": role},
            )
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(f"Created {role.lower()} account: {username}")
            users[username] = user

        leader = users["leader1"]
        today = timezone.localdate()
        for name, description, tasks in PROJECTS:
            project, created = Project.objects.get_or_create(
                owner=leader, name=name, defaults={"description": description}
            )
            if not created:
                continue
            project.members.add(users["member1"], users["member2"])
            for title, status, assignee, days in tasks:
                Task.objects.create(
                    project=project,
                    title=title,
                    status=status,
                    assigned_to=users[assignee] if assignee else None,
                    created_by=leader,
                    due_date=today + datetime.timedelta(days=days),
                )
            self.stdout.write(f"Created project: {name} ({len(tasks)} tasks)")

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
