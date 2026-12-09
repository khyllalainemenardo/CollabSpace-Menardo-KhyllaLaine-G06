"""Fill the course SRS and SDD Word templates for Collab Space and export them to PDF.

The templates in docs/source/templates/ are used as they are: their cover pages, logo, fonts,
heading numbering, headers and footers are kept, and only the placeholder / instruction text is
replaced. New paragraphs and tables copy the formatting of the template's own paragraphs.

    python render_diagrams.py                         # once, or after changing diagrams.py
    python fill_templates.py --url https://<service>.onrender.com

Needs python-docx and, for the PDF export and the table-of-contents page numbers, Microsoft Word.
"""
import argparse
import subprocess
from copy import deepcopy
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from docx.table import Table
from docx.text.paragraph import Paragraph

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
TPL = HERE / "templates"
SHOTS = HERE / "screenshots"
DIA = HERE / "diagrams"

TITLE = "Collab Space: A Real-Time Team Project Management Tool with AI-Assisted Task Distribution"
AUTHOR = "Khylla Laine Menardo"
SECTION = "G06"
COURSE_CODE = "CSIT327-G06"
COURSE_NAME = "INFORMATION MANAGEMENT 2"
REPO = "https://github.com/khyllalainemenardo/CollabSpace-Menardo-KhyllaLaine-G06"
DATE_SRS = "December 9, 2026"
DATE_SDD = "09 December 2026"
SRS_VERSION = "2.0 (Final)"
SDD_VERSION = "1.0"
BASE = "CollabSpace-Menardo-KhyllaLaine-G06"


# ====================================================================== generic helpers

def body_items(doc):
    return list(doc.element.body.iterchildren())


def is_p(el):
    return el.tag == qn("w:p")


def ptext(el):
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def pstyle(el):
    s = el.find(qn("w:pPr") + "/" + qn("w:pStyle"))
    return s.get(qn("w:val")) if s is not None else ""


def first_rpr(el):
    r = el.find(qn("w:r"))
    rpr = r.find(qn("w:rPr")) if r is not None else None
    return deepcopy(rpr) if rpr is not None else None


def blank_from(proto):
    """A copy of a template paragraph with its paragraph formatting but no content."""
    p = deepcopy(proto)
    for child in list(p):
        if child.tag != qn("w:pPr"):
            p.remove(child)
    return p


def add_text(p, text, rpr=None, bold=None, italic=None, size=None):
    """Append runs; **text** inside text is bold."""
    parts = text.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        r = OxmlElement("w:r")
        rp = deepcopy(rpr) if rpr is not None else OxmlElement("w:rPr")
        if bold or (i % 2 == 1):
            rp.append(OxmlElement("w:b"))
        if italic:
            rp.append(OxmlElement("w:i"))
        if size:
            for tag in ("w:sz", "w:szCs"):
                e = OxmlElement(tag)
                e.set(qn("w:val"), str(int(size * 2)))
                rp.append(e)
        r.append(rp)
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = part
        r.append(t)
        p.append(r)
    return p


def make_p(proto, text="", rpr=None, **kw):
    p = blank_from(proto)
    if text:
        add_text(p, text, rpr if rpr is not None else first_rpr(proto), **kw)
    return p


def set_text(el, text, rpr=None):
    keep = rpr if rpr is not None else first_rpr(el)
    for child in list(el):
        if child.tag != qn("w:pPr"):
            el.remove(child)
    add_text(el, text, keep)


def set_align(p, value):
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr")
        p.insert(0, ppr)
    for old in ppr.findall(qn("w:jc")):
        ppr.remove(old)
    jc = OxmlElement("w:jc")
    jc.set(qn("w:val"), value)
    # w:jc must come before w:rPr inside pPr
    rpr = ppr.find(qn("w:rPr"))
    if rpr is not None:
        rpr.addprevious(jc)
    else:
        ppr.append(jc)


def set_keep_next(p):
    ppr = p.find(qn("w:pPr"))
    if ppr is not None and ppr.find(qn("w:keepNext")) is None:
        k = OxmlElement("w:keepNext")
        style = ppr.find(qn("w:pStyle"))
        if style is not None:
            style.addnext(k)
        else:
            ppr.insert(0, k)


class Inserter:
    """Inserts elements one after another, starting after an anchor element."""

    def __init__(self, doc, anchor):
        self.doc, self.last = doc, anchor

    def put(self, el):
        self.last.addnext(el)
        self.last = el
        return el


def picture_p(doc, proto, path, width_in, align="center"):
    p = blank_from(proto)
    for n in p.findall(qn("w:pPr") + "/" + qn("w:numPr")):
        n.getparent().remove(n)
    set_align(p, align)
    Paragraph(p, doc._body).add_run().add_picture(str(path), width=Inches(width_in))
    return p


def font_rpr(name=None, size=None):
    rp = OxmlElement("w:rPr")
    if name:
        f = OxmlElement("w:rFonts")
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            f.set(qn(a), name)
        rp.append(f)
    if size:
        for tag in ("w:sz", "w:szCs"):
            e = OxmlElement(tag)
            e.set(qn("w:val"), str(int(size * 2)))
            rp.append(e)
    return rp


def make_table(doc, head, rows, widths_in, font_pt, indent_twips=0, header_fill="D9D9D9", font=None):
    t = doc.add_table(rows=1 + len(rows), cols=len(head))
    t.style = doc.styles["Table Grid"]
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    tbl = t._tbl
    tblpr = tbl.tblPr
    if indent_twips:
        ind = OxmlElement("w:tblInd")
        ind.set(qn("w:w"), str(indent_twips))
        ind.set(qn("w:type"), "dxa")
        tblpr.append(ind)
    for r, values in enumerate([head] + rows):
        row = t.rows[r]
        if r == 0:
            trpr = row._tr.get_or_add_trPr()
            h = OxmlElement("w:tblHeader")
            trpr.append(h)
        for c, value in enumerate(values):
            cell = row.cells[c]
            cell.width = Inches(widths_in[c])
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.left_indent = Pt(0)
            p.paragraph_format.first_line_indent = Pt(0)
            add_text(p._p, str(value), font_rpr(font) if font else None, bold=(r == 0), size=font_pt)
            if r == 0:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:color"), "auto")
                shd.set(qn("w:fill"), header_fill)
                cell._tc.get_or_add_tcPr().append(shd)
    for c, w in enumerate(widths_in):
        t.columns[c].width = Inches(w)
    tbl.getparent().remove(tbl)
    return tbl


# ====================================================================== SRS

SRS_FEATURES = [
    ("User Registration", "A guest creates an account and chooses the Team Leader or Member role.", [
        "FR-01: The system shall let a guest register with a username, first name, last name, email, role and a password entered twice.",
        "FR-02: The system shall reject a username or email that is already used (email compared without regard to case).",
        "FR-03: The system shall check the password with Django's password validators (at least 8 characters, not too common, not only numbers, not too similar to the user's details) and require both entries to match.",
        "FR-04: The system shall store only a hashed password, never the plain text.",
        "FR-05: On success the system shall show “Account created successfully! You can now log in.” and open the login page. On failure it shall keep the entered values and show the field errors.",
        "FR-06: A logged-in user who opens the registration page shall be sent to their dashboard."]),
    ("Login and Logout", "Registered users sign in with their username and password and sign out when finished.", [
        "FR-07: The system shall log a user in with a valid username and password and show an error message for invalid credentials.",
        "FR-08: The system shall log the user out through a POST form, end the session and return to the login page.",
        "FR-09: The session shall end when the browser is closed.",
        "FR-10: Every page except login and registration shall require login. A guest who opens one is sent to the login page."]),
    ("Role-Based Dashboards", "After logging in, each user lands on the dashboard for their role.", [
        "FR-11: The system shall send a Team Leader to the Team Leader Dashboard and a Member to the Member Dashboard after login.",
        "FR-12: The Team Leader Dashboard shall list the projects the leader owns and offer a “+ Create Project” link.",
        "FR-13: The Member Dashboard shall list the Member's tasks that are not Done, each with a link to its project, and the projects the Member belongs to with their leader.",
        "FR-14: If a user opens the other role's dashboard, the system shall redirect them with “You do not have permission to access that page.”"]),
    ("User Profile", "Each user views and edits their own profile.", [
        "FR-15: The system shall show the logged-in user's name, username, email, contact number, role and profile photo.",
        "FR-16: The system shall let the user edit their first name, last name, email, contact number and profile photo.",
        "FR-17: The email must not belong to another account, and the contact number must have 7 to 15 digits with an optional leading “+”.",
        "FR-18: The profile URLs contain no user ID, so a user can only view and edit their own profile."]),
    ("Project Management (Core Feature)", "A Team Leader creates projects and chooses which Members belong to them.", [
        "FR-19: A Team Leader shall be able to create a project with a name (3 to 150 characters), an optional description, and Members chosen from the registered Member accounts.",
        "FR-20: A Team Leader shall not be able to have two projects with the same name (case-insensitive).",
        "FR-21: A Team Leader shall be able to edit their own project. Tasks assigned to a removed Member shall be unassigned in the same database transaction.",
        "FR-22: A Team Leader shall be able to delete their own project after a confirmation page. Deleting a project deletes its tasks.",
        "FR-23: The project list shall show a Team Leader only the projects they own and a Member only the projects they belong to.",
        "FR-24: Opening another leader's project for editing or deleting shall return the 404 page. A user who is not the owner or a member and opens a project shall be redirected with “You are not part of that project.”"]),
    ("Task Board (Core Feature)", "Each project has a board with To-Do, In Progress and Done columns.", [
        "FR-25: The project page shall show its tasks in three columns (To-Do, In Progress, Done) with title, description, assignee and due date.",
        "FR-26: A Team Leader shall be able to add a task with a title (3 to 200 characters), description, status, due date and assignee.",
        "FR-27: The system shall reject a due date in the past when it is set or changed (“Due date cannot be in the past.”).",
        "FR-28: A task can only be assigned to a Member of its project.",
        "FR-29: A Team Leader shall be able to edit every field of tasks in their projects and delete a task after a confirmation page.",
        "FR-30: A Member shall be able to change only the status of a task assigned to them, and only while still a member of the project. The other fields are shown but disabled.",
        "FR-31: When a Member tries a Team Leader-only action, the system shall redirect them with an error message and change nothing."]),
    ("Error Handling and Access Control", "Hardening that applies to every feature.", [
        "FR-32: Unknown URLs and IDs shall show the custom “Page not found” page (HTTP 404). Server errors shall show the custom “Something went wrong” page (HTTP 500), never a Django debug page.",
        "FR-33: Every create, update and delete action shall show a success message, or an error message when it fails.",
        "FR-34: Records shall be deleted only by a POST request from the confirmation page. Opening a delete URL with GET deletes nothing.",
        "FR-35: Every form that sends data shall include a CSRF token."]),
]


def srs_content(url):
    """Content blocks placed under each template heading (matched by heading text)."""
    return {
        "Project Title": [("p", f"**{TITLE}**"),
                          ("p", "The built and deployed system is called Collab Space. The words “Real-Time” and “AI-Assisted Task Distribution” "
                                "in the approved title describe the long-term goal. Live board updates and AI-assisted assignment were not built "
                                "in this version. Section 1.6 lists them as future work.")],
        "Project Background": [
            ("p", "Small teams such as student groups working on school projects, remote teams and freelancers often split up work over "
                  "group chats, shared spreadsheets and private notes. When a team cannot meet in person, these scattered tools make it "
                  "hard to see who is doing what and how far along the work is."),
            ("bullets", ["**What is the current problem or difficulty?** Tasks are announced in chat messages that get buried, deadlines live in separate files, and progress is only known by asking each person.",
                         "**Who experiences this problem?** Team leaders, who need to divide and follow up on work, and team members, who need to know exactly what is assigned to them and when it is due.",
                         "**Why is a software system needed?** One shared place that stores each project, its members and its tasks, with a visible status for every task, removes the need to collect updates by hand and keeps a single source of truth."])],
        "Problem Statement": [("p", "Small teams lack a simple, central place to assign tasks to specific members, set due dates and see the progress "
                                    "of every task at a glance. As a result tasks are lost or duplicated, deadlines are missed and leaders cannot easily "
                                    "tell which work is still pending.")],
        "Project Objectives": [
            ("p", "**General objective:** to develop and deploy a secure web-based project management tool where Team Leaders create projects, "
                  "assign tasks to Members and track progress on a To-Do / In Progress / Done board."),
            ("p", "**Specific objectives:**"),
            ("bullets", ["Provide account registration, login and logout, and a profile page for every user.",
                         "Give Team Leaders and Members separate dashboards and permissions based on their role.",
                         "Let Team Leaders create, edit and delete projects and choose which Members belong to each project.",
                         "Let Team Leaders create, assign, edit and delete tasks with a status and a due date.",
                         "Let Members see the tasks assigned to them and update their status.",
                         "Validate all input on the server and stop users from opening or changing records that are not theirs.",
                         "Deploy the system publicly over HTTPS with a hosted PostgreSQL database."])],
        "Scope of the Project": [
            ("p", "The deployed version of Collab Space includes:"),
            ("bullets", ["**Account features:** registration with role selection (Team Leader or Member), login, logout, role-based dashboards, and viewing and editing one's own profile (name, email, contact number, profile photo).",
                         "**Project management:** Team Leaders create, view, edit and delete their own projects and add or remove Members.",
                         "**Task board:** tasks with title, description, status, due date and assignee, shown in To-Do, In Progress and Done columns. Team Leaders manage all tasks in their projects. Members update the status of their own tasks.",
                         "**Hardening:** server-side validation, business rules, role and ownership checks, CSRF protection, POST-only deletes with a confirmation page, database constraints, custom 404 and 500 pages, and 16 automated tests.",
                         "**Deployment:** Render web service with gunicorn and WhiteNoise, Supabase PostgreSQL database, HTTPS, and environment-based settings."])],
        "Limitations of the Project": [
            ("p", "The following were planned in the original proposal but are not built in this version. They are future work:"),
            ("table", ["Feature", "Status"], [
                ["AI-assisted task distribution (“Smart Assign”): suggesting an assignee based on workload", "Future work"],
                ["Real-time board updates (WebSockets). Other users must refresh the page to see changes", "Future work"],
                ["File sharing: uploading documents to a project", "Future work"],
                ["Threaded comments on tasks", "Future work"],
                ["Deadline alerts and notifications (in-app or email)", "Future work"],
                ["Password reset by email. The system sends no email", "Future work"],
                ["Permanent storage for profile photos. Photos are kept on the web server's disk, which the free Render plan erases on every redeploy or restart", "Known limitation"],
                ["Approval of Team Leader accounts. Any user may register as a Team Leader. This is by design, since a leader only controls their own projects", "By design"],
                ["Native mobile app. The system is a website only, usable in a mobile browser", "Not in scope"]], [4.6, 1.3]),
            ("p", "Because the site runs on Render's free plan, it goes to sleep after 15 minutes without visitors, and the first request after that can take up to about a minute.")],
        "Product Perspective": [
            ("p", "Collab Space is a new, self-contained **web application**. It is built with the Django framework using the Model–View–Template "
                  "pattern. The server renders HTML pages, so users only need a web browser. Data is stored in a PostgreSQL database hosted on "
                  "Supabase, and the application runs on Render behind HTTPS. The system does not depend on any other application. Its "
                  "architecture is shown in the companion Software Design Description (SDD)."),
            ("p", f"Deployment link: {url}"),
            ("p", f"Repository: {REPO}")],
        "User and Characteristics": [
            ("table", ["User type", "Characteristics", "What they can do"], [
                ["Guest", "Anyone who is not logged in.", "Open the login and registration pages only."],
                ["Team Leader", "A student group leader, project lead or freelancer coordinating others. Comfortable with basic web forms.",
                 "Create, edit and delete their own projects; add or remove Members; create, assign, edit and delete tasks; change any task's status in their projects; manage own profile."],
                ["Member", "A teammate who carries out assigned work. Needs a quick view of what to do next.",
                 "View only the projects they belong to and their task boards; see their open tasks on the dashboard; change the status of tasks assigned to them; manage own profile."],
                ["Administrator", "The developer or instructor with a Django superuser account.",
                 "Manage users, projects and tasks through the Django admin site (/admin/)."]], [1.05, 2.2, 2.65])],
        "Operating Environment": [
            ("table", ["Layer", "Requirement"], [
                ["Client", "Any up-to-date web browser (Chrome, Edge, Firefox, Safari) on a desktop, laptop or phone, with an internet connection. Nothing to install."],
                ["Web hosting", "Render web service (free plan), Python 3.12, gunicorn 27 WSGI server, HTTPS provided by Render."],
                ["Application", "Django 6.1, django-environ 0.14, WhiteNoise 6.12 (static files), Pillow 13 (images), psycopg2-binary 2.9 (PostgreSQL driver)."],
                ["Database", "Supabase PostgreSQL, reached through the Supabase session pooler with SSL."],
                ["Development tools", "Visual Studio Code, Python virtual environment, Git and GitHub (develop → main branching with pull requests)."]], [1.3, 4.6])],
        "Assumptions and Dependencies": [
            ("bullets", ["Users have a working internet connection and a modern browser with cookies enabled.",
                         "Render and Supabase remain available on their free plans until final grades are released.",
                         "Each user keeps their own login details private. Test accounts use test passwords only.",
                         "A Team Leader adds Members to a project before assigning tasks to them, since tasks can only be assigned to project members.",
                         "Secrets (SECRET_KEY, DATABASE_URL) are set as environment variables on Render and are never stored in the repository.",
                         "The system depends on Django and the open-source packages listed in requirements.txt."])],
        "System Features and Functional Requirements": [
            ("p", "Features 1 to 4 are the standard account features. Features 5 and 6 are the core feature (Project & Task Board). "
                  "Feature 7 covers the hardening added in Project Development 3.")],
        "Non-Functional Requirements": [
            ("table", ["ID", "Quality", "Requirement"], [
                ["NFR-01", "Security", "The deployed site runs with DEBUG=False. HTTP requests are redirected to HTTPS. Session and CSRF cookies are sent only over HTTPS, and HSTS is enabled. SECRET_KEY and database credentials come from environment variables, and only the deployment domain is allowed in ALLOWED_HOSTS and CSRF_TRUSTED_ORIGINS."],
                ["NFR-02", "Security", "Passwords are hashed with Django's PBKDF2 hasher. Database access uses the Django ORM only (no raw SQL), and template output is auto-escaped."],
                ["NFR-03", "Access control", "Every view requires login. Role checks are made on the server (role_required), and records are looked up by owner or membership, so changing an ID in the URL never exposes another user's data."],
                ["NFR-04", "Data integrity", "The database enforces unique usernames and emails, one project name per leader, and valid task statuses. Deleting a project deletes its tasks. Deleting a user keeps their tasks but unassigns them. Multi-step saves run inside transaction.atomic()."],
                ["NFR-05", "Usability", "Each page has the same navigation bar, and every action ends with a clear success or error message. Forms keep the entered values when there are errors. Deletes ask for confirmation."],
                ["NFR-06", "Performance", "List and board pages load related records with select_related to avoid extra queries. Once the server is awake, pages should load in under 2 seconds on a normal connection."],
                ["NFR-07", "Availability", "The site stays online on Render until final grades are released. On the free plan the first request after 15 idle minutes may take up to about a minute."],
                ["NFR-08", "Maintainability", "The code is split into two Django apps (accounts, projects). 16 automated tests cover the core feature, and all work goes through feature/fix/deploy branches and pull requests into develop, then main."],
                ["NFR-09", "Portability", "The site works in any modern desktop or mobile browser with nothing to install."],
                ["NFR-10", "Deployability", "A single build script installs packages, collects static files, applies migrations and creates the test accounts. Static files are served by WhiteNoise."]], [0.7, 1.1, 4.1])],
        "System Models (Diagrams)": [("p", "The diagrams below describe the system as it is built and deployed.")],
        "Entity + Relationship Diagrams": [("img", DIA / "erd.png", 6.0, "Figure 1. ERD of the Collab Space database (PostgreSQL on Supabase)")],
        "Use Case Models": [("img", DIA / "use_case.png", 6.0, "Figure 2. Use case diagram (dashed: future work)")],
        "Activity Diagram": [("img", DIA / "activity.png", 5.6, "Figure 3. Activity diagram: create a project, assign a task, and update its status")],
        "Class Diagram": [("img", DIA / "class_full.png", 6.0, "Figure 4. Class diagram of the models and forms")],
        "Sequence Diagram": [("img", DIA / "seq_task_status.png", 6.0, "Figure 5. Sequence diagram: a Member changes the status of their task"),
                             ("p", "Sequence diagrams for every other transaction are in the SDD, Section 3.")],
        "References": [("bullets", [
            "Django Software Foundation. Django documentation (version 6.1). https://docs.djangoproject.com/",
            "Django Software Foundation. Deployment checklist. https://docs.djangoproject.com/en/stable/howto/deployment/checklist/",
            "Render. Deploy a Django app on Render. https://render.com/docs/deploy-django",
            "Supabase. Connecting to Postgres. https://supabase.com/docs/guides/database/connecting-to-postgres",
            "WhiteNoise. Using WhiteNoise with Django. https://whitenoise.readthedocs.io/",
            "django-environ. Documentation. https://django-environ.readthedocs.io/",
            "IEEE Std 830-1998. Recommended Practice for Software Requirements Specifications."])],
        "Appendices": [
            ("p", "**Appendix A. Test accounts** (test passwords only)"),
            ("table", ["Role", "Username", "Email", "Password"], [
                ["Team Leader", "leader_test", "leader@test.com", "TestPass!234"],
                ["Member", "member_test", "member@test.com", "TestPass!234"],
                ["Member", "member2_test", "member2@test.com", "TestPass!234"]], [1.3, 1.4, 1.7, 1.5]),
            ("p", "The Team Leader owns two sample projects, “Capstone Website” and “Research Paper”, with both Members added and tasks in every column."),
            ("p", "**Appendix B. URL map**"),
            ("table", ["URL", "Page", "Who"], [
                ["/accounts/register/", "Register", "Guest"], ["/accounts/login/", "Login", "Guest"],
                ["/accounts/logout/ (POST)", "Logout", "Logged-in user"],
                ["/accounts/dashboard/", "Redirects to the role dashboard", "Logged-in user"],
                ["/accounts/leader/dashboard/", "Team Leader Dashboard", "Team Leader"],
                ["/accounts/member/dashboard/", "Member Dashboard", "Member"],
                ["/accounts/profile/, /accounts/profile/edit/", "View / edit own profile", "Logged-in user"],
                ["/projects/", "Project list", "Leader, Member"], ["/projects/new/", "New project", "Team Leader"],
                ["/projects/<id>/", "Task board", "Owner, project members"],
                ["/projects/<id>/edit/, /projects/<id>/delete/", "Edit / delete project", "Owner"],
                ["/projects/<id>/tasks/new/", "New task", "Owner"],
                ["/projects/tasks/<id>/edit/", "Edit task", "Owner; assignee (status only)"],
                ["/projects/tasks/<id>/delete/", "Delete task", "Owner"],
                ["/admin/", "Django admin site", "Administrator"]], [2.6, 1.9, 1.4]),
            ("p", "**Appendix C. Automated tests.** Run with python manage.py test: 15 tests, all passing."),
            ("table", ["#", "Test", "Checks"], [
                ["1", "test_member_dashboard_lists_own_tasks", "Member dashboard opens and lists the Member's tasks"],
                ["2", "test_leader_can_create_project", "Valid project is saved with owner and members"],
                ["3", "test_leader_can_create_task", "Valid task is saved with created_by"],
                ["4", "test_project_name_is_required", "Empty project name is rejected"],
                ["5", "test_duplicate_project_name_rejected", "Same project name for one leader is rejected"],
                ["6", "test_task_due_date_in_past_rejected", "Past due date is rejected"],
                ["7", "test_task_cannot_be_assigned_to_non_member", "Assignee outside the project is rejected"],
                ["8", "test_login_required_for_projects", "Guest is redirected to login"],
                ["9", "test_member_cannot_create_project", "Member is blocked from a leader-only page"],
                ["10", "test_other_leader_cannot_edit_project", "Another leader's project returns 404"],
                ["11", "test_outsider_cannot_view_project", "Non-member is redirected with an error"],
                ["12", "test_member_can_only_change_status", "Member changes status only"],
                ["13", "test_removed_member_loses_task_access", "Removed member's task is unassigned and blocked"],
                ["14", "test_delete_needs_post_confirmation", "GET on a delete URL deletes nothing"],
                ["15", "test_invalid_id_shows_custom_404", "Unknown ID shows the custom 404 page"]], [0.35, 3.0, 2.55]),
            ("p", "**Appendix D. Screenshots of the deployed system**"),
            ("img", SHOTS / "leader_dashboard.png", 5.2, "Team Leader Dashboard"),
            ("img", SHOTS / "member_dashboard.png", 5.2, "Member Dashboard"),
            ("img", SHOTS / "project_board.png", 5.2, "Task board (Team Leader view)"),
            ("img", SHOTS / "task_error.png", 5.2, "Validation error: due date in the past"),
            ("img", SHOTS / "member_blocked.png", 5.2, "Member blocked from a Team Leader-only page"),
            ("img", SHOTS / "not_found.png", 5.2, "Custom 404 page")],
    }


TIMELINE = [
    ["Increment", "Planned Activity"],
    ["Proposal", "Proposal preparation and approval; requirements gathering (done)"],
    ["Project Development 1", "Standard features: registration, login and logout, role-based dashboards, user profile; Supabase database setup (done)"],
    ["Project Development 2", "Core feature: Project & Task Board (done, submitted 23 Nov 2026)"],
    ["Project Development 3", "Hardening: validation, access control, data integrity, custom error pages, automated tests (done, submitted 07 Dec 2026)"],
    ["Deployment", "Production settings, Render + Supabase deployment, member dashboard fix, test accounts, final SRS and SDD (December 2026)"],
    ["Future work", "AI Smart Assign, real-time updates, file sharing, comments, deadline alerts"],
]


def fill_srs(url, out_docx):
    doc = docx.Document(str(TPL / "SRS_Template.docx"))
    items = body_items(doc)
    by_text = lambda txt: next(e for e in items if is_p(e) and ptext(e).strip() == txt)

    # ---- cover (keep the logo and layout; fill the placeholders)
    set_text(by_text("IT342-[Section]"), COURSE_CODE)
    name_p = by_text("SYSTEMS INTEGRATION AND ARCHITECTURE 1")
    set_text(name_p, COURSE_NAME)
    if " " in COURSE_NAME and len(COURSE_NAME) > 20:
        # break before the last two words so the name sits on two balanced lines, like the template's
        t = name_p.find(".//" + qn("w:t"))
        words = COURSE_NAME.split()
        t.text = " ".join(words[:-2])
        br = OxmlElement("w:br")
        t.addnext(br)
        t2 = OxmlElement("w:t")
        t2.set(qn("xml:space"), "preserve")
        t2.text = " ".join(words[-2:])
        br.addnext(t2)
    cover_lines = {"Project Title:": TITLE, "Prepared By:": f"{AUTHOR} ({SECTION})",
                   "Date of Submission:": DATE_SRS, "Version:": SRS_VERSION}
    version_p = None
    for label, value in cover_lines.items():
        el = by_text(label)
        set_text(el, f"{label} {value}")
        version_p = el
    title_label = by_text(f"Project Title: {TITLE}")
    spacer = title_label.getprevious()
    if spacer is not None and is_p(spacer) and not ptext(spacer).strip() and spacer.find(".//" + qn("w:pict")) is None:
        spacer.getparent().remove(spacer)
    ins = Inserter(doc, version_p)
    for label, value in (("Deployment Link:", url), ("GitHub Repository:", REPO)):
        ins.put(make_p(version_p, f"{label} {value}"))

    # ---- prototypes from the template body
    body_proto = by_text("Write the approved project title.")
    bullet_proto = by_text("What is the current problem or difficulty?")
    feature_heading_proto = by_text("Feature 1:")
    timeline_tbl = next(e for e in items if e.tag == qn("w:tbl"))
    body_rpr = first_rpr(body_proto)

    start = items.index(next(e for e in items if is_p(e) and pstyle(e) == "Heading1" and ptext(e).strip() == "Introduction"))
    body = [e for e in items[start:] if e.tag != qn("w:sectPr")]

    # Remove every instruction paragraph (non-heading) and the empty spacer heading; keep the timeline table.
    for e in body:
        if e is timeline_tbl:
            continue
        if not is_p(e) or not pstyle(e).startswith("Heading") or not ptext(e).strip():
            e.getparent().remove(e)
    feature_headings = [e for e in body if is_p(e) and ptext(e).strip().startswith("Feature ") and e.getparent() is not None]

    caption_proto = blank_from(body_proto)
    set_align(caption_proto, "center")

    def emit(ins, block):
        kind = block[0]
        if kind == "p":
            ins.put(make_p(body_proto, block[1], body_rpr))
        elif kind == "bullets":
            for b in block[1]:
                ins.put(make_p(bullet_proto, b, first_rpr(bullet_proto)))
        elif kind == "table":
            ins.put(make_table(doc, block[1], block[2], block[3], 9.5, indent_twips=360))
            ins.put(make_p(body_proto, "", body_rpr))
        elif kind == "img":
            p = picture_p(doc, body_proto, block[1], block[2])
            set_keep_next(p)
            ins.put(p)
            ins.put(make_p(caption_proto, block[3], body_rpr, italic=True, size=9.5))

    content = srs_content(url)
    live = [e for e in body if e.getparent() is not None]
    for h in live:
        if not is_p(h):
            continue
        name = ptext(h).strip()
        if name in content:
            ins = Inserter(doc, h)
            for block in content[name]:
                emit(ins, block)

    # ---- features: reuse the template's "Feature N:" heading and Description / Functional Requirements format
    anchor = feature_headings[0].getprevious()
    for fh in feature_headings:
        fh.getparent().remove(fh)
    ins = Inserter(doc, anchor)
    for i, (name, desc, frs) in enumerate(SRS_FEATURES, 1):
        h = deepcopy(feature_heading_proto)
        set_text(h, f"Feature {i}: {name}")
        ins.put(h)
        ins.put(make_p(body_proto, f"**Description:** {desc}", body_rpr))
        ins.put(make_p(body_proto, "**Functional Requirements:**", body_rpr))
        for fr in frs:
            ins.put(make_p(body_proto, f"- {fr}", body_rpr))

    # ---- timeline: keep the template table, put it in the flow after its heading, and fill its rows
    tblpr = timeline_tbl.find(qn("w:tblPr"))
    for fl in tblpr.findall(qn("w:tblpPr")):
        tblpr.remove(fl)
    rows = timeline_tbl.findall(qn("w:tr"))
    proto_row = rows[1]
    for r in rows[1:]:
        timeline_tbl.remove(r)
    first_row_cells = rows[0].findall(qn("w:tc"))
    for c, value in zip(first_row_cells, TIMELINE[0]):
        set_text(c.find(qn("w:p")), value)
    for values in TIMELINE[1:]:
        r = deepcopy(proto_row)
        for c, value in zip(r.findall(qn("w:tc")), values):
            set_text(c.find(qn("w:p")), value)
        timeline_tbl.append(r)
    timeline_heading = next(e for e in body_items(doc) if is_p(e) and ptext(e).strip().startswith("Initial Project Timeline"))
    timeline_tbl.getparent().remove(timeline_tbl)
    timeline_heading.addnext(timeline_tbl)
    timeline_tbl.addnext(make_p(body_proto, "", body_rpr))

    doc.core_properties.title = f"Collab Space SRS"
    doc.core_properties.author = AUTHOR
    doc.save(str(out_docx))


# ====================================================================== SDD

SCHEMA = {
    "accounts_user": "id, username (unique), password (hash), first_name, last_name, email (unique), role, contact_number, profile_photo, is_active, last_login, date_joined",
    "django_session": "session_key, session_data, expire_date",
    "projects_project": "id, name, description, owner_id → accounts_user, created_at; UNIQUE(owner_id, name)",
    "projects_project_members": "id, project_id → projects_project, user_id → accounts_user",
    "projects_task": "id, project_id → projects_project, title, description, status, due_date, assigned_to_id → accounts_user, created_by_id → accounts_user, created_at",
}

MODULES = [
    ("Module 1: Accounts (Standard Features)", "class_accounts", [
        dict(name="User Registration", ui=[("register", "Register page"), ("register_error", "Register page with validation errors")],
             front=[("register.html", "Registration form: username, first and last name, email, role (Team Leader / Member), password and confirmation. Shows field errors and messages.", "Django template, HTML form (POST, CSRF token)")],
             back=[("register (accounts/views.py)", "Shows the form, validates and saves the new user, then redirects to login with a success message. Sends logged-in users to their dashboard.", "Django function-based view"),
                   ("RegisterForm (accounts/forms.py)", "Extends UserCreationForm. Makes name and email required, checks the email is unique (case-insensitive), runs the password validators.", "Django form class")],
             seq="seq_register", data=[("accounts_user", "SELECT (uniqueness check), INSERT")]),
        dict(name="Login and Logout", ui=[("login", "Login page"), ("login_error", "Login with invalid credentials")],
             front=[("login.html", "Username and password form with error message.", "Django template, HTML form (POST)"),
                    ("base.html navigation", "Shows Dashboard, the username and a Logout button (POST form) when logged in, or Login and Register links otherwise.", "Django base template")],
             back=[("LoginView / LogoutView (accounts/urls.py)", "Django's built-in authentication views. redirect_authenticated_user=True. The session ends when the browser closes (SESSION_EXPIRE_AT_BROWSER_CLOSE).", "Django class-based views"),
                   ("Authentication and session middleware", "Attaches request.user. @login_required sends guests to the login page.", "Django middleware")],
             seq="seq_login", data=[("accounts_user", "SELECT, UPDATE last_login"), ("django_session", "INSERT on login, DELETE on logout")]),
        dict(name="Role-Based Dashboard", ui=[("leader_dashboard", "Team Leader Dashboard"), ("member_dashboard", "Member Dashboard")],
             front=[("leader_dashboard.html", "Lists the leader's projects with a “+ Create Project” link.", "Django template"),
                    ("member_dashboard.html", "“My Tasks” (open tasks with project links) and “Projects I'm In” with the leader's name.", "Django template")],
             back=[("dashboard, leader_dashboard, member_dashboard (accounts/views.py)", "dashboard redirects by role. Each role dashboard queries its own data.", "Django function-based views"),
                   ("role_required (accounts/decorators.py)", "Wraps login_required. A user with the wrong role is redirected with “You do not have permission to access that page.”", "Python decorator")],
             seq="seq_dashboard", data=[("projects_project", "SELECT where owner = user (leader)"), ("projects_task", "SELECT where assigned_to = user and status ≠ DONE (member)"), ("projects_project_members", "SELECT projects of the member")]),
        dict(name="View and Edit Profile", ui=[("profile", "My Profile"), ("profile_edit", "Edit profile form")],
             front=[("profile.html", "Shows photo, name, username, email, contact number and role.", "Django template"),
                    ("profile_edit.html", "Form for name, email, contact number and photo upload.", "Django template, multipart HTML form")],
             back=[("profile, profile_edit (accounts/views.py)", "Always use request.user (no ID in the URL), so users can only see and edit themselves.", "Django function-based views"),
                   ("ProfileForm (accounts/forms.py)", "ModelForm. Checks the email is not used by another account. The model's RegexValidator checks the contact number.", "Django ModelForm")],
             seq="seq_profile", data=[("accounts_user", "SELECT, UPDATE; photo file saved under media/profile_photos/")]),
    ]),
    ("Module 2: Project Management (Core Feature)", "class_projects", [
        dict(name="Create and Edit Project", ui=[("project_form", "New Project form with Members to tick"), ("project_list", "Project list")],
             front=[("projects/form.html", "Shared form page: project name, description and a checkbox list of Member accounts.", "Django template, HTML form (POST)"),
                    ("projects/project_list.html", "Lists the projects the user owns or belongs to.", "Django template")],
             back=[("project_create, project_update (projects/views.py)", "Leader only. Save inside transaction.atomic(). On edit, tasks of removed members are unassigned. Projects are looked up with owner = request.user.", "Django function-based views"),
                   ("ProjectForm (projects/forms.py)", "ModelForm. members limited to role = MEMBER. clean_name() rejects a duplicate name for the same owner.", "Django ModelForm")],
             seq="seq_project_save", data=[("projects_project", "SELECT (duplicate check), INSERT / UPDATE"), ("projects_project_members", "INSERT / DELETE"), ("projects_task", "UPDATE assigned_to = NULL for removed members")]),
        dict(name="Delete Project", ui=[("project_delete", "Delete confirmation page")],
             front=[("projects/confirm_delete.html", "Asks the user to confirm. The delete button submits a POST form with a CSRF token.", "Django template, HTML form (POST)")],
             back=[("project_delete (projects/views.py)", "Leader only. GET shows the confirmation. Only POST deletes. Another leader's project returns 404.", "Django function-based view")],
             seq="seq_project_delete", data=[("projects_project", "DELETE"), ("projects_task", "DELETE (ON DELETE CASCADE)"), ("projects_project_members", "DELETE (cascade)")]),
        dict(name="View Task Board", ui=[("project_board", "Task board (Team Leader view)"), ("member_board", "Task board (Member view: Edit only on own tasks)")],
             front=[("projects/project_detail.html", "Project details, members, leader actions, and three columns: To-Do, In Progress, Done.", "Django template, CSS grid"),
                    ("projects/task_card.html", "One card per task: title, description, assignee, due date, and Edit / Delete links depending on the user.", "Django template include")],
             back=[("project_detail (projects/views.py)", "Allows the owner and members only. Others are redirected with “You are not part of that project.”", "Django function-based view"),
                   ("is_member(project, user)", "Checks project membership.", "Helper function")],
             seq="seq_board", data=[("projects_project", "SELECT with owner"), ("projects_project_members", "SELECT (membership check)"), ("projects_task", "SELECT with assigned_to")]),
    ]),
    ("Module 3: Task Management (Core Feature)", "class_tasks", [
        dict(name="Create Task", ui=[("task_form", "New Task form"), ("task_error", "Validation error: due date in the past")],
             front=[("projects/form.html", "Task form: title, description, status, due date (date picker) and assignee (project members only).", "Django template, HTML form (POST)")],
             back=[("task_create (projects/views.py)", "Leader only, own projects only. Sets task.project and created_by.", "Django function-based view"),
                   ("TaskForm (projects/forms.py)", "assigned_to choices = project members. clean_due_date() rejects past dates. Title is at least 3 characters.", "Django ModelForm")],
             seq="seq_task_create", data=[("projects_task", "INSERT"), ("projects_project_members", "SELECT (assignee choices)")]),
        dict(name="Update Task / Change Status", ui=[("task_member_edit", "Member editing their task (only Status can be changed)")],
             front=[("projects/form.html", "Same task form. For a Member every field except Status is disabled.", "Django template, HTML form (POST)")],
             back=[("task_update (projects/views.py)", "The owner can edit everything. The assignee can edit the status only while still a project member. Everyone else is redirected with “You can only update tasks assigned to you.”", "Django function-based view"),
                   ("TaskForm (projects/forms.py)", "Disabled fields keep their stored values. The due date is checked only when it changes.", "Django ModelForm")],
             seq="seq_task_update", data=[("projects_task", "SELECT, UPDATE"), ("projects_project_members", "SELECT (membership check)")]),
        dict(name="Delete Task", ui=[("task_delete", "Delete task confirmation")],
             front=[("projects/confirm_delete.html", "Confirmation page with a POST delete button.", "Django template, HTML form (POST)")],
             back=[("task_delete (projects/views.py)", "Leader only. The task is looked up with project__owner = request.user (else 404). Only POST deletes.", "Django function-based view")],
             seq="seq_task_delete", data=[("projects_task", "DELETE")]),
    ]),
]


def fill_sdd(url, out_docx):
    doc = docx.Document(str(TPL / "SDD_Template.docx"))
    items = body_items(doc)
    by_text = lambda txt: next(e for e in items if is_p(e) and ptext(e).strip() == txt)

    # ---- page header of the main section: fill the template's own placeholders
    for section in doc.sections:
        for t in section.header._element.iter(qn("w:t")):
            if t.text and "Insert Title here" in t.text:
                t.text = t.text.replace("Insert Title here", "Collab Space")
            if t.text and "N.n" in t.text:
                t.text = t.text.replace("N.n", SDD_VERSION)
            if t.text and "DD MMMM YYYY" in t.text:
                t.text = t.text.replace("DD MMMM YYYY", DATE_SDD)

    # ---- cover: system title under "for", then author and links in the blank lines below
    for_p = next(e for e in items if is_p(e) and ptext(e).strip() == "for")
    title_p = deepcopy(for_p)
    set_text(title_p, TITLE)
    for r in title_p.iter(qn("w:rPr")):
        for i in r.findall(qn("w:i")):
            r.remove(i)
        r.append(OxmlElement("w:b"))
    for_p.addnext(title_p)
    blanks = []
    e = title_p.getnext()
    while e is not None and is_p(e) and not ptext(e).strip() and e.find(".//" + qn("w:sectPr")) is None:
        blanks.append(e)
        e = e.getnext()
    meta = [f"Prepared by: {AUTHOR} ({SECTION})", f"Document Version: {SDD_VERSION}   |   Published: {DATE_SDD}",
            f"Deployment Link: {url}", f"GitHub Repository: {REPO}"]
    target = blanks[-len(meta) - 1:-1] if len(blanks) > len(meta) else blanks[:len(meta)]
    for p, text in zip(target, meta):
        set_text(p, text, font_rpr("Arial", 10.5))
        set_align(p, "center")
    # one blank line fewer for the added title, so the cover still fits on one page
    if blanks:
        blanks[0].getparent().remove(blanks[0])

    # ---- prototypes
    normal_proto = next(e for e in items if is_p(e) and pstyle(e) == "" and e.find(qn("w:pPr") + "/" + qn("w:ind")) is not None
                        and e.getprevious() is not None and ptext(e.getprevious()).strip() == "Purpose")
    tb = [e for e in items if is_p(e) and pstyle(e) == "Textbody"]
    lvl = {}
    for e in tb:
        num = e.find(qn("w:pPr") + "/" + qn("w:numPr") + "/" + qn("w:ilvl"))
        if num is not None and num.get(qn("w:val")) not in lvl:
            lvl[num.get(qn("w:val"))] = e
    l0, l1, l2 = lvl["0"], lvl["1"], lvl["2"]
    plain_tb = next(e for e in tb if e.find(qn("w:pPr") + "/" + qn("w:numPr")) is None and not ptext(e).strip())
    h3_proto = next(e for e in items if is_p(e) and pstyle(e) == "Heading3")
    h4_proto = next(e for e in items if is_p(e) and pstyle(e) == "Heading4")

    def para(text, proto=normal_proto, **kw):
        return make_p(proto, text, first_rpr(proto) if first_rpr(proto) is not None else None, **kw)

    def caption(text):
        p = blank_from(plain_tb)
        set_align(p, "center")
        add_text(p, text, font_rpr("Arial"), italic=True, size=8.5)
        return p

    def table(head, rows, widths, indent=0):
        return make_table(doc, head, rows, widths, 9, indent_twips=indent, font="Arial")

    # ---- Change History Signature
    ch = by_text("Change History Signature")
    ins = Inserter(doc, ch.getnext())
    ins.put(table(["Version", "Date", "Description of change", "Author"],
                  [[SDD_VERSION, DATE_SDD, "First complete SDD, written for the deployed system: architecture, Accounts, Project Management and Task Management modules.", AUTHOR]],
                  [0.8, 1.3, 3.4, 1.4]))

    # ---- Preface
    set_text(by_text("___"), (
        "This document describes the design of Collab Space as it is built and deployed. It goes with the Software Requirements "
        f"Specification ({BASE}-SRS.pdf), which lists the requirements this design meets. Section 1 introduces the document, "
        "Section 2 shows the architecture and deployment, and Section 3 describes each module transaction by transaction: its user "
        "interface, front-end and back-end components, class and sequence diagrams, and the data it uses. All screenshots are taken "
        "from the running system using the test accounts."))

    # ---- 1. Introduction
    def after_heading(name):
        return next(e for e in body_items(doc) if is_p(e) and pstyle(e) in ("Heading1", "Heading2") and ptext(e).strip() == name)

    def clear_until_heading(h):
        e = h.getnext()
        while e is not None and is_p(e) and not pstyle(e).startswith("Heading") and e.find(".//" + qn("w:sectPr")) is None:
            nxt = e.getnext()
            e.getparent().remove(e)
            e = nxt

    sections = {
        "Purpose": [para("This Software Design Description (SDD) describes how Collab Space is built: its architecture, modules, front-end "
                         "and back-end components, classes, interactions and data. It is written for the instructor and for any developer who "
                         "maintains the system, and it matches the version deployed on Render.")],
        "Scope": [para("Collab Space is a Django web application where Team Leaders create projects, add Members and assign tasks, and Members "
                       "update task status on a To-Do / In Progress / Done board. This document covers the three built modules: Accounts, Project "
                       "Management and Task Management. It also covers the production deployment (Render, gunicorn, WhiteNoise, Supabase PostgreSQL). "
                       "Features not yet built (AI Smart Assign, real-time updates, file sharing, comments, deadline alerts) are out of scope "
                       "and listed as future work in the SRS.")],
        "Definitions and Acronyms": [table(["Term", "Meaning"], [
            ["Team Leader", "User role that owns projects and manages their tasks"], ["Member", "User role that is added to projects and works on assigned tasks"],
            ["MVT", "Model–View–Template, Django's version of MVC"], ["ORM", "Object-Relational Mapper: Django's database layer"],
            ["CSRF", "Cross-Site Request Forgery; Django checks a token on every POST"], ["WSGI", "Web Server Gateway Interface; gunicorn runs the Django app through it"],
            ["CRUD", "Create, Read, Update, Delete"], ["ERD", "Entity-Relationship Diagram"],
            ["SRS", "Software Requirements Specification (companion document)"], ["HSTS", "HTTP Strict Transport Security"]], [1.6, 5.2], indent=144)],
        "References": [para(x) for x in [
            f"1. {BASE}-SRS.pdf: Software Requirements Specification for Collab Space, version {SRS_VERSION}.",
            "2. Django documentation, version 6.1. https://docs.djangoproject.com/",
            "3. Render: Deploy a Django app. https://render.com/docs/deploy-django",
            "4. Supabase: Connecting to Postgres. https://supabase.com/docs/guides/database/connecting-to-postgres",
            "5. WhiteNoise documentation. https://whitenoise.readthedocs.io/",
            "6. IEEE Std 1016-2009: Software Design Descriptions."]],
    }
    for name, els in sections.items():
        h = after_heading(name)
        clear_until_heading(h)
        ins = Inserter(doc, h)
        for el in els:
            ins.put(el)
        if name != "References":
            ins.put(blank_from(normal_proto))

    # ---- 2. Architectural Design
    arch = after_heading("Architectural Design")
    clear_until_heading(arch)
    ins = Inserter(doc, arch)
    ins.put(blank_from(plain_tb))
    p = picture_p(doc, plain_tb, DIA / "architecture.png", 6.6)
    set_keep_next(p)
    ins.put(p)
    ins.put(caption("Figure 1. Block diagram of Collab Space and its deployment"))
    ins.put(table(["Layer", "Technology", "Role"], [
        ["Front end", "Django templates (HTML5), inline CSS in base.html, HTML forms", "Server-rendered pages. There is no JavaScript framework. Forms post back to Django views."],
        ["Web server", "gunicorn 27 on Render", "Runs the WSGI application (config.wsgi). Render adds HTTPS in front of it."],
        ["Application", "Django 6.1 (accounts and projects apps)", "URL routing, views, forms, validation, authentication, sessions, messages, admin site."],
        ["Static files", "WhiteNoise 6.12", "Serves collected, compressed and versioned static files (admin CSS/JS) from STATIC_ROOT."],
        ["Configuration", "django-environ", "Reads SECRET_KEY, DEBUG, DATABASE_URL, ALLOWED_HOSTS and CSRF_TRUSTED_ORIGINS from environment variables."],
        ["Data", "Supabase PostgreSQL via psycopg2", "Stores users, sessions, projects, members and tasks. The schema is managed by Django migrations."],
        ["Media", "Pillow + local file system", "Profile photos are saved in media/ and served by Django. They are not kept between Render deploys (known limitation)."],
        ["Delivery", "GitHub → Render", "A push to main triggers build.sh (pip install, collectstatic, migrate, seed_demo), then gunicorn starts."]],
        [1.1, 2.2, 3.5], indent=144))
    ins.put(para("Request flow: the browser sends an HTTPS request to Render. gunicorn passes it to Django. The middleware enforces HTTPS "
                 "and security headers, serves static files (WhiteNoise), and loads the session, CSRF token and logged-in user. The URL router "
                 "picks a view. The view checks login, role and ownership, uses forms to validate input, reads or writes PostgreSQL through "
                 "the ORM, and renders a template or redirects with a message."))
    p = picture_p(doc, plain_tb, DIA / "erd.png", 6.4)
    set_keep_next(p)
    ins.put(p)
    ins.put(caption("Figure 2. Database schema (ERD) used by all modules"))

    # ---- 3. Detailed Design: rebuild the module / transaction outline with the template's own outline paragraphs
    detail = after_heading("Detailed Design")
    e = detail.getnext()
    while e is not None and e.tag != qn("w:sectPr"):
        nxt = e.getnext()
        if e.find(".//" + qn("w:sectPr")) is None:
            e.getparent().remove(e)
        e = nxt
    ins = Inserter(doc, detail)

    def outline(proto, text):
        return make_p(proto, text, first_rpr(proto))

    def image_under(path, width, cap):
        p = picture_p(doc, plain_tb, path, width)
        set_keep_next(p)
        ins.put(p)
        ins.put(caption(cap))

    for mi, (mname, cls, txs) in enumerate(MODULES, 1):
        h3 = deepcopy(h3_proto)
        set_text(h3, mname)
        ins.put(h3)
        for ti, tx in enumerate(txs, 1):
            h4 = deepcopy(h4_proto)
            set_text(h4, f"{mi}.{ti} {tx['name']}")
            ins.put(h4)
            ins.put(outline(l0, "User Interface Design"))
            for shot, cap in tx["ui"]:
                image_under(SHOTS / f"{shot}.png", 5.0, cap)
            ins.put(outline(l0, "Front-end component(s)"))
            for name, desc, kind in tx["front"]:
                ins.put(outline(l1, name))
                ins.put(outline(l2, f"Description and purpose: {desc}"))
                ins.put(outline(l2, f"Component type or format: {kind}"))
            ins.put(outline(l0, "Back-end component(s)"))
            for name, desc, kind in tx["back"]:
                ins.put(outline(l1, name))
                ins.put(outline(l2, f"Description and purpose: {desc}"))
                ins.put(outline(l2, f"Component type or format: {kind}"))
            ins.put(outline(l0, "Object-Oriented Components"))
            ins.put(outline(l1, "Class Diagram"))
            image_under(DIA / f"{cls}.png", 6.0, f"Class diagram: {mname.split(':')[1].split('(')[0].strip()} module")
            ins.put(outline(l1, "Sequence Diagram"))
            image_under(DIA / f"{tx['seq']}.png", 6.0, f"Sequence diagram: {tx['name']}")
            ins.put(outline(l0, "Data Design"))
            ins.put(outline(l1, "ERD or schema (full ERD: Figure 2)"))
            ins.put(table(["Table", "Columns", "Operations in this transaction"],
                          [[t, SCHEMA[t], op] for t, op in tx["data"]], [1.5, 3.4, 1.8], indent=720))
            ins.put(blank_from(plain_tb))

    doc.core_properties.title = "Collab Space SDD"
    doc.core_properties.author = AUTHOR
    doc.save(str(out_docx))


# ====================================================================== Word: update TOC, export PDF

WORD_PS = r"""
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  foreach ($pair in $args) {
    $src, $pdf = $pair -split '\|'
    $doc = $word.Documents.Open($src, $false, $false, $false)
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1)
    $doc.Close($false)
    Write-Output "exported $pdf"
  }
} finally {
  if ($word.Documents.Count -eq 0) { $word.Quit() }
}
"""


def export_pdfs(pairs):
    script = HERE / "_export.ps1"
    script.write_text(WORD_PS, encoding="utf-8")
    try:
        args = [f"{d}|{p}" for d, p in pairs]
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *args], check=True, timeout=900)
    finally:
        script.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://collabspace-etpi.onrender.com", help="deployment link for the cover pages")
    ap.add_argument("--no-pdf", action="store_true", help="only write the .docx files")
    args = ap.parse_args()
    url = args.url.rstrip("/")
    srs_docx, sdd_docx = HERE / f"{BASE}-SRS.docx", HERE / f"{BASE}-SDD.docx"
    fill_srs(url, srs_docx)
    fill_sdd(url, sdd_docx)
    print("wrote", srs_docx.name, sdd_docx.name)
    if not args.no_pdf:
        export_pdfs([(srs_docx, DOCS / f"{BASE}-SRS.pdf"), (sdd_docx, DOCS / f"{BASE}-SDD.pdf")])


if __name__ == "__main__":
    main()
