"""Render the SVG diagrams in diagrams.py to PNG files (docs/source/diagrams/) using headless Edge/Chrome."""
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageChops

import diagrams as D

HERE = Path(__file__).resolve().parent
OUT = HERE / "diagrams"
BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

SEQUENCES = {
    "seq_task_status": (
        ["Member (browser)", "Django URLs", "task_update view", "TaskForm", "PostgreSQL"],
        [("Member (browser)", "Django URLs", "POST /projects/tasks/<id>/edit/", "call"),
         ("Django URLs", "task_update view", "task_update(request, pk)", "call"),
         ("task_update view", "PostgreSQL", "get Task + Project (404 if missing)", "call"),
         ("task_update view", "task_update view", "is assignee and still a member?", "self"),
         ("task_update view", "TaskForm", "bind POST, disable non-status fields", "call"),
         ("TaskForm", "task_update view", "is_valid()", "ret"),
         ("task_update view", "PostgreSQL", "UPDATE projects_task SET status", "call"),
         ("task_update view", "Member (browser)", "302 to board + “Task updated.”", "ret"),
         ("Member (browser)", "Django URLs", "GET /projects/<id>/ (card in new column)", "call")]),
    "seq_register": (["Guest (browser)", "register view", "RegisterForm", "PostgreSQL"], [
        ("Guest (browser)", "register view", "POST /accounts/register/", "call"),
        ("register view", "RegisterForm", "RegisterForm(request.POST)", "call"),
        ("RegisterForm", "PostgreSQL", "email / username already used?", "call"),
        ("RegisterForm", "RegisterForm", "password validators, match", "self"),
        ("RegisterForm", "register view", "is_valid() = True", "ret"),
        ("register view", "PostgreSQL", "INSERT accounts_user (hashed password)", "call"),
        ("register view", "Guest (browser)", "302 to login + success message", "ret")]),
    "seq_login": (["User (browser)", "LoginView", "Django auth", "PostgreSQL"], [
        ("User (browser)", "LoginView", "POST /accounts/login/", "call"),
        ("LoginView", "Django auth", "authenticate(username, password)", "call"),
        ("Django auth", "PostgreSQL", "SELECT user, check hash", "call"),
        ("Django auth", "LoginView", "user or None", "ret"),
        ("LoginView", "PostgreSQL", "create session (django_session)", "call"),
        ("LoginView", "User (browser)", "302 to /accounts/dashboard/ (or error)", "ret"),
        ("User (browser)", "LoginView", "POST /accounts/logout/ → session ended", "call")]),
    "seq_dashboard": (["User (browser)", "dashboard view", "role dashboard view", "PostgreSQL"], [
        ("User (browser)", "dashboard view", "GET /accounts/dashboard/", "call"),
        ("dashboard view", "dashboard view", "check request.user.role", "self"),
        ("dashboard view", "User (browser)", "302 to leader/ or member/ dashboard", "ret"),
        ("User (browser)", "role dashboard view", "GET role dashboard", "call"),
        ("role dashboard view", "role dashboard view", "role_required: right role?", "self"),
        ("role dashboard view", "PostgreSQL", "projects owned / open tasks + projects", "call"),
        ("role dashboard view", "User (browser)", "200 dashboard page", "ret")]),
    "seq_profile": (["User (browser)", "profile_edit view", "ProfileForm", "PostgreSQL"], [
        ("User (browser)", "profile_edit view", "POST /accounts/profile/edit/ (multipart)", "call"),
        ("profile_edit view", "ProfileForm", "ProfileForm(POST, FILES, instance=user)", "call"),
        ("ProfileForm", "PostgreSQL", "email used by another account?", "call"),
        ("ProfileForm", "profile_edit view", "is_valid()", "ret"),
        ("profile_edit view", "PostgreSQL", "UPDATE accounts_user; save photo file", "call"),
        ("profile_edit view", "User (browser)", "302 to /accounts/profile/ + message", "ret")]),
    "seq_project_save": (["Leader (browser)", "project_create / update", "ProjectForm", "PostgreSQL"], [
        ("Leader (browser)", "project_create / update", "POST /projects/new/ or /<id>/edit/", "call"),
        ("project_create / update", "project_create / update", "role_required('LEADER')", "self"),
        ("project_create / update", "ProjectForm", "ProjectForm(POST, owner=user)", "call"),
        ("ProjectForm", "PostgreSQL", "same name for this owner?", "call"),
        ("ProjectForm", "project_create / update", "is_valid()", "ret"),
        ("project_create / update", "PostgreSQL", "atomic: save project + members", "call"),
        ("project_create / update", "PostgreSQL", "(edit) unassign removed members' tasks", "call"),
        ("project_create / update", "Leader (browser)", "302 to board + message", "ret")]),
    "seq_project_delete": (["Leader (browser)", "project_delete view", "PostgreSQL"], [
        ("Leader (browser)", "project_delete view", "GET /projects/<id>/delete/", "call"),
        ("project_delete view", "PostgreSQL", "get project where owner = user (else 404)", "call"),
        ("project_delete view", "Leader (browser)", "200 confirmation page", "ret"),
        ("Leader (browser)", "project_delete view", "POST (Yes, delete)", "call"),
        ("project_delete view", "PostgreSQL", "DELETE project (CASCADE tasks, members)", "call"),
        ("project_delete view", "Leader (browser)", "302 to /projects/ + “Project deleted.”", "ret")]),
    "seq_board": (["User (browser)", "project_detail view", "PostgreSQL", "Template"], [
        ("User (browser)", "project_detail view", "GET /projects/<id>/", "call"),
        ("project_detail view", "PostgreSQL", "get project + owner (404 if missing)", "call"),
        ("project_detail view", "project_detail view", "owner or member?", "self"),
        ("project_detail view", "PostgreSQL", "tasks + assigned_to (select_related)", "call"),
        ("project_detail view", "Template", "render project_detail.html", "call"),
        ("Template", "User (browser)", "200 board: To-Do / In Progress / Done", "ret")]),
    "seq_task_create": (["Leader (browser)", "task_create view", "TaskForm", "PostgreSQL"], [
        ("Leader (browser)", "task_create view", "POST /projects/<id>/tasks/new/", "call"),
        ("task_create view", "PostgreSQL", "get project where owner = user (else 404)", "call"),
        ("task_create view", "TaskForm", "TaskForm(POST, project=project)", "call"),
        ("TaskForm", "TaskForm", "title, due date not past, assignee is member", "self"),
        ("TaskForm", "task_create view", "is_valid()", "ret"),
        ("task_create view", "PostgreSQL", "INSERT projects_task (created_by = user)", "call"),
        ("task_create view", "Leader (browser)", "302 to board + “Task added.”", "ret")]),
    "seq_task_update": (["User (browser)", "task_update view", "TaskForm", "PostgreSQL"], [
        ("User (browser)", "task_update view", "POST /projects/tasks/<id>/edit/", "call"),
        ("task_update view", "PostgreSQL", "get task + project (404 if missing)", "call"),
        ("task_update view", "task_update view", "owner, or assignee still a member?", "self"),
        ("task_update view", "TaskForm", "bind; member: disable all but status", "call"),
        ("TaskForm", "task_update view", "is_valid()", "ret"),
        ("task_update view", "PostgreSQL", "UPDATE projects_task", "call"),
        ("task_update view", "User (browser)", "302 to board + “Task updated.”", "ret")]),
    "seq_task_delete": (["Leader (browser)", "task_delete view", "PostgreSQL"], [
        ("Leader (browser)", "task_delete view", "GET /projects/tasks/<id>/delete/", "call"),
        ("task_delete view", "PostgreSQL", "get task where project owner = user (else 404)", "call"),
        ("task_delete view", "Leader (browser)", "200 confirmation page", "ret"),
        ("Leader (browser)", "task_delete view", "POST (Yes, delete)", "call"),
        ("task_delete view", "PostgreSQL", "DELETE projects_task", "call"),
        ("task_delete view", "Leader (browser)", "302 to board + “Task deleted.”", "ret")]),
}


def all_svgs():
    svgs = {
        "erd": D.erd(), "use_case": D.use_case(), "activity": D.activity(), "class_full": D.class_full(),
        "class_accounts": D.class_accounts(), "class_projects": D.class_projects("project"),
        "class_tasks": D.class_projects("task"), "architecture": D.architecture(),
    }
    for name, (parts, msgs) in SEQUENCES.items():
        svgs[name] = D.sequence(parts, msgs)
    return svgs


def browser():
    for b in BROWSERS:
        if os.path.exists(b):
            return b
    found = shutil.which("msedge") or shutil.which("google-chrome") or shutil.which("chrome")
    if not found:
        raise SystemExit("Microsoft Edge or Google Chrome is needed to render the diagrams.")
    return found


def render(name, svg, work):
    w, h = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
    w, h = int(w), int(h)
    sized = re.sub(r'style="width:100%;max-width:\d+px;height:auto;', f'style="width:{w}px;height:{h}px;', svg, count=1)
    page = Path(work) / f"{name}.html"
    page.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>html,body{{margin:0;background:#fff}}</style></head><body>{sized}</body></html>", encoding="utf-8")
    out = OUT / f"{name}.png"
    if out.exists():
        out.unlink()
    subprocess.run([browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                    "--force-device-scale-factor=2", f"--window-size={w},{h + 4}",
                    f"--user-data-dir={Path(work) / ('p_' + name)}", f"--screenshot={out}", page.as_uri()],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    deadline, size = time.time() + 90, -1
    while time.time() < deadline:  # the browser may finish writing after the launcher exits
        if out.exists() and out.stat().st_size > 0 and out.stat().st_size == size:
            break
        size = out.stat().st_size if out.exists() else -1
        time.sleep(1)
    else:
        raise SystemExit(f"Could not render {name}")
    im = Image.open(out).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    if box:
        pad = 12
        im = im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad)))
    im.save(out)


def main():
    OUT.mkdir(exist_ok=True)
    work = tempfile.mkdtemp(prefix="collab_diagrams_")
    for name, svg in all_svgs().items():
        render(name, svg, work)
        print("rendered", name)
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
