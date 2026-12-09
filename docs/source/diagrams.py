"""SVG diagrams for the Collab Space SRS and SDD (no external tools needed)."""
from html import escape

FONT = "font-family:Arial,Helvetica,sans-serif"
INK = "#1f2933"
LINE = "#3e4c59"
HEAD = "#dbe7f3"
SOFT = "#f5f7fa"


def _svg(w, h, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'style="width:100%;max-width:{w}px;height:auto;{FONT}">'
        '<defs>'
        f'<marker id="arr" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker>'
        f'<marker id="open" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10" fill="none" stroke="{LINE}" stroke-width="1.3"/></marker>'
        f'<marker id="tri" viewBox="0 0 12 12" refX="12" refY="6" markerWidth="12" markerHeight="12" orient="auto">'
        f'<path d="M0,0 L12,6 L0,12 z" fill="#fff" stroke="{LINE}" stroke-width="1.2"/></marker>'
        '</defs>'
        f'{body}</svg>'
    )


def t(x, y, s, size=12, anchor="middle", weight="normal", fill=INK, italic=False):
    style = "font-style:italic;" if italic else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
            f'font-weight="{weight}" fill="{fill}" style="{style}">{escape(s)}</text>')


def ln(x1, y1, x2, y2, end="arr", dashed=False, start=None, width=1.3):
    dash = ' stroke-dasharray="5,4"' if dashed else ""
    me = f' marker-end="url(#{end})"' if end else ""
    ms = f' marker-start="url(#{start})"' if start else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{LINE}" '
            f'stroke-width="{width}"{dash}{me}{ms}/>')


def path(d, end="arr", dashed=False):
    dash = ' stroke-dasharray="5,4"' if dashed else ""
    me = f' marker-end="url(#{end})"' if end else ""
    return f'<path d="{d}" fill="none" stroke="{LINE}" stroke-width="1.3"{dash}{me}/>'


def rect(x, y, w, h, fill="#fff", rx=4, stroke=LINE, dashed=False, sw=1.2):
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{dash}/>')


def table_box(x, y, w, title, rows, stereo=None, sections=None, row_h=17):
    """A class or table box. rows: list of str. sections: list of lists (class compartments)."""
    sections = sections if sections is not None else [rows]
    head_h = 34 if stereo else 24
    h = head_h + sum(max(len(s), 1) * row_h + 8 for s in sections)
    out = [rect(x, y, w, h, fill="#fff", rx=2), f'<rect x="{x}" y="{y}" width="{w}" height="{head_h}" fill="{HEAD}" stroke="{LINE}" stroke-width="1.2"/>']
    if stereo:
        out.append(t(x + w / 2, y + 13, stereo, 10, italic=True))
        out.append(t(x + w / 2, y + 28, title, 12.5, weight="bold"))
    else:
        out.append(t(x + w / 2, y + 17, title, 12.5, weight="bold"))
    cy = y + head_h
    for i, sec in enumerate(sections):
        if i:
            out.append(ln(x, cy, x + w, cy, end=None))
        for j, r in enumerate(sec):
            weight = "bold" if r.startswith("PK ") else "normal"
            out.append(t(x + 8, cy + 15 + j * row_h, r, 11, anchor="start", weight=weight))
        cy += max(len(sec), 1) * row_h + 8
    return "".join(out), h


# ---------------------------------------------------------------- ERD

def erd():
    b = []
    user, uh = table_box(20, 20, 250, "accounts_user", [
        "PK id : bigint", "username : varchar(150) UNIQUE", "password : varchar(128) (hashed)",
        "first_name : varchar(150)", "last_name : varchar(150)", "email : varchar(254) UNIQUE",
        "role : varchar(10) LEADER | MEMBER", "contact_number : varchar(20)", "profile_photo : varchar(100)",
        "is_staff, is_superuser, is_active : bool", "last_login, date_joined : timestamptz"])
    proj, ph = table_box(470, 20, 260, "projects_project", [
        "PK id : bigint", "name : varchar(150)", "description : text", "FK owner_id → accounts_user",
        "created_at : timestamptz", "UNIQUE (owner_id, name)"])
    mem, mh = table_box(330, 250, 210, "projects_project_members", [
        "PK id : bigint", "FK project_id → projects_project", "FK user_id → accounts_user",
        "UNIQUE (project_id, user_id)"])
    task, th = table_box(560, 250, 270, "projects_task", [
        "PK id : bigint", "FK project_id → projects_project", "title : varchar(200)", "description : text",
        "status : varchar(20) TODO | IN_PROGRESS | DONE", "due_date : date NULL",
        "FK assigned_to_id → accounts_user NULL", "FK created_by_id → accounts_user NULL",
        "created_at : timestamptz"])
    b += [user, proj, mem, task]
    # owner: user 1 -- N project
    b.append(ln(270, 60, 470, 60, end=None))
    b += [t(282, 54, "1", 11), t(455, 54, "N", 11), t(370, 52, "owns (CASCADE)", 10.5, fill="#52606d")]
    # members join
    pb = 20 + ph
    b.append(path(f"M 600 {pb} L 600 200 L 470 200 L 470 250", end=None))
    b += [t(608, pb + 14, "1", 11, anchor="start"), t(478, 244, "N", 11, anchor="start"), t(540, 194, "has members", 10.5, fill="#52606d")]
    b.append(path("M 270 170 L 300 170 L 300 290 L 330 290", end=None))
    b += [t(282, 164, "1", 11), t(320, 284, "N", 11), t(305, 230, "is member", 10.5, anchor="start", fill="#52606d")]
    # project 1 -- N task
    b.append(path(f"M 700 {pb} L 700 250", end=None))
    b += [t(708, pb + 14, "1", 11, anchor="start"), t(708, 244, "N", 11, anchor="start"), t(712, 200, "contains (CASCADE)", 10.5, anchor="start", fill="#52606d")]
    # user -- task assigned / created
    b.append(path("M 145 " + str(20 + uh) + " L 145 470 L 560 470", end=None))
    b += [t(153, 20 + uh + 14, "1", 11, anchor="start"), t(548, 464, "N", 11),
          t(250, 464, "assigned to / created by (SET_NULL)", 10.5, anchor="start", fill="#52606d")]
    return _svg(850, 500, "".join(b))


# ---------------------------------------------------------------- Use case

def stick(x, y, label):
    return "".join([
        f'<circle cx="{x}" cy="{y}" r="10" fill="#fff" stroke="{LINE}" stroke-width="1.4"/>',
        ln(x, y + 10, x, y + 38, end=None, width=1.4), ln(x - 16, y + 20, x + 16, y + 20, end=None, width=1.4),
        ln(x, y + 38, x - 13, y + 58, end=None, width=1.4), ln(x, y + 38, x + 13, y + 58, end=None, width=1.4),
        t(x, y + 76, label, 12, weight="bold")])


def ell(cx, cy, label, w=150, future=False):
    dash = ' stroke-dasharray="5,4"' if future else ""
    fill = "#fff" if not future else "#fafafa"
    return (f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2}" ry="17" fill="{fill}" stroke="{LINE}" stroke-width="1.2"{dash}/>'
            + t(cx, cy + 4, label, 11))


def use_case():
    b = [rect(150, 10, 560, 590, fill=SOFT, rx=6), t(430, 32, "Collab Space", 14, weight="bold")]
    common = [("Register", 60), ("Log in / Log out", 100), ("View role dashboard", 140), ("View / edit own profile", 180)]
    leader = [("Create project & choose members", 240), ("Edit project / remove members", 280), ("Delete project", 320),
              ("Add task (assign, due date)", 360), ("Edit any task field", 400), ("Delete task", 440)]
    member = [("View projects I belong to", 240), ("View task board", 300), ("Update status of my task", 360)]
    b += [stick(60, 60, "Guest"), stick(60, 300, "Team Leader"), stick(800, 300, "Member"), stick(800, 470, "Administrator")]
    for name, y in common:
        b.append(ell(430, y, name, 200))
    for name, y in leader:
        b.append(ell(300, y, name, 220))
    for name, y in member:
        b.append(ell(580, y, name, 200))
    b.append(ell(580, 450, "Manage users & data (Django admin)", 230))
    b.append(ell(430, 540, "AI Smart Assign (future work)", 230, future=True))
    for _, y in common[:2]:
        b.append(ln(80, 85, 330, y, end=None))
    for _, y in common:
        b.append(ln(80, 330, 330, y, end=None))
        b.append(ln(780, 330, 530, y, end=None))
    for _, y in leader:
        b.append(ln(80, 330, 190, y, end=None))
    for _, y in member:
        b.append(ln(780, 330, 680, y, end=None))
    b.append(ln(780, 495, 695, 450, end=None))
    b.append(t(430, 585, "Dashed = not built yet (future work)", 10.5, fill="#52606d", italic=True))
    return _svg(860, 610, "".join(b))


# ---------------------------------------------------------------- Activity

def act_node(cx, y, label, w=210, h=34):
    return rect(cx - w / 2, y, w, h, fill="#fff", rx=14) + t(cx, y + h / 2 + 4, label, 11)


def diamond(cx, cy, label, r=34):
    return (f'<polygon points="{cx},{cy - r} {cx + r * 1.9},{cy} {cx},{cy + r} {cx - r * 1.9},{cy}" '
            f'fill="#fff" stroke="{LINE}" stroke-width="1.2"/>' + t(cx, cy + 4, label, 10.5))


def activity():
    b = []
    lanes = [("Team Leader", 20), ("System", 300), ("Member", 580)]
    for name, x in lanes:
        b.append(rect(x, 10, 270, 760, fill=SOFT, rx=0))
        b.append(f'<rect x="{x}" y="10" width="270" height="28" fill="{HEAD}" stroke="{LINE}" stroke-width="1.2"/>')
        b.append(t(x + 135, 29, name, 12.5, weight="bold"))
    L, S, M = 155, 435, 715
    b.append(f'<circle cx="{L}" cy="62" r="9" fill="{INK}"/>')
    b.append(ln(L, 71, L, 88))
    b.append(act_node(L, 88, "Log in"))
    b.append(ln(L + 105, 105, S - 105, 105))
    b.append(act_node(S, 88, "Check role, open dashboard"))
    b.append(ln(S - 105, 115, L + 60, 150, end="arr"))
    b.append(act_node(L, 150, "Create project, tick members"))
    b.append(path(f"M {L + 105} 167 L {S} 167 L {S} 186"))
    b.append(diamond(S, 220, "Name valid & unique?", 38))
    b.append(path(f"M {S - 72} 220 L {L} 220 L {L} 184", end="arr"))
    b.append(t(L + 8, 212, "no: show error", 10, anchor="start", fill="#9b2226"))
    b.append(ln(S, 258, S, 280))
    b.append(t(S + 8, 270, "yes", 10, anchor="start"))
    b.append(act_node(S, 280, "Save project + members"))
    b.append(ln(S - 105, 297, L + 105, 330))
    b.append(act_node(L, 316, "Add task (title, due, assignee)"))
    b.append(ln(L + 105, 333, S - 65, 380))
    b.append(diamond(S, 390, "Due date ok & assignee", 42))
    b.append(t(S, 404, "is a member?", 10.5))
    b.append(path(f"M {S - 80} 390 L {L} 390 L {L} 350", end="arr"))
    b.append(t(L + 8, 382, "no: show error", 10, anchor="start", fill="#9b2226"))
    b.append(ln(S, 432, S, 450))
    b.append(t(S + 8, 442, "yes", 10, anchor="start"))
    b.append(act_node(S, 450, "Save task in To-Do column"))
    b.append(ln(S + 105, 467, M - 60, 500))
    b.append(act_node(M, 500, "See task under My Tasks"))
    b.append(ln(M, 534, M, 556))
    b.append(act_node(M, 556, "Open board, edit own task"))
    b.append(ln(M, 590, M, 612))
    b.append(act_node(M, 612, "Change status, save"))
    b.append(ln(M - 105, 629, S + 60, 660))
    b.append(diamond(S, 668, "Still assignee & member?", 40))
    b.append(path(f"M {S + 76} 668 L {M} 668 L {M} 700", end="arr"))
    b.append(t(S + 95, 660, "no: access denied", 10, anchor="start", fill="#9b2226"))
    b.append(act_node(M, 700, "See error message", 180, 30))
    b.append(ln(S, 708, S, 722))
    b.append(t(S + 8, 718, "yes", 10, anchor="start"))
    b.append(act_node(S, 722, "Move card to new column", 200, 30))
    b.append(ln(S, 752, S, 758))
    b.append(f'<circle cx="{S}" cy="764" r="5" fill="{INK}"/><circle cx="{S}" cy="764" r="9" fill="none" stroke="{INK}" stroke-width="1.5"/>')
    return _svg(870, 780, "".join(b))


# ---------------------------------------------------------------- Class diagrams

def class_full():
    b = []
    au, _ = table_box(20, 15, 190, "AbstractUser", [], stereo="Django", sections=[["username, email, password", "first_name, last_name"], ["set_password()", "check_password()"]])
    user, uh = table_box(20, 160, 230, "User", [], sections=[
        ["email : EmailField (unique)", "role : LEADER | MEMBER", "contact_number : CharField", "profile_photo : ImageField"],
        ["__str__() : str", "get_role_display() : str"]])
    proj, ph = table_box(330, 160, 240, "Project", [], sections=[
        ["name : CharField(150)", "description : TextField", "owner : FK User", "members : M2M User", "created_at : DateTimeField"],
        ["__str__() : str"]])
    task, th = table_box(650, 160, 250, "Task", [], sections=[
        ["title : CharField(200)", "description : TextField", "status : TODO|IN_PROGRESS|DONE", "due_date : DateField",
         "assigned_to : FK User (null)", "created_by : FK User (null)", "created_at : DateTimeField"],
        ["__str__() : str"]])
    rf, _ = table_box(20, 420, 200, "RegisterForm", [], stereo="UserCreationForm", sections=[["clean_email()"]])
    pf, _ = table_box(240, 420, 170, "ProfileForm", [], stereo="ModelForm", sections=[["clean_email()"]])
    prf, _ = table_box(440, 420, 200, "ProjectForm", [], stereo="ModelForm", sections=[["members : multiple choice", "clean_name()"]])
    tf, _ = table_box(670, 420, 230, "TaskForm", [], stereo="ModelForm", sections=[["assigned_to ⊂ project.members", "clean_title()", "clean_due_date()"]])
    b += [au, user, proj, task, rf, pf, prf, tf]
    b.append(ln(115, 160, 115, 113, end="tri"))
    b += [ln(250, 200, 330, 200, end=None), t(262, 194, "1", 11), t(320, 194, "*", 12), t(290, 214, "owns", 10, fill="#52606d")]
    b += [ln(250, 240, 330, 240, end=None), t(262, 234, "*", 12), t(320, 234, "*", 12), t(290, 254, "member of", 10, fill="#52606d")]
    b += [ln(570, 220, 650, 220, end=None), t(582, 214, "1", 11), t(640, 214, "*", 12), t(610, 234, "has tasks", 10, fill="#52606d")]
    b.append(path("M 135 " + str(160 + uh) + " L 135 395 L 775 395 L 775 " + str(160 + th), end=None))
    b += [t(143, 160 + uh + 14, "1", 11, anchor="start"), t(783, 160 + th + 14, "*", 12, anchor="start"), t(455, 390, "assigned_to / created_by", 10, fill="#52606d")]
    b.append(ln(100, 420, 100, 160 + uh, end="open", dashed=True))
    b.append(ln(325, 420, 200, 160 + uh, end="open", dashed=True))
    b.append(ln(540, 420, 450, 160 + ph, end="open", dashed=True))
    b.append(ln(800, 420, 800, 160 + th, end="open", dashed=True))
    b.append(t(460, 525, "Dashed arrows: form edits / validates the model", 10.5, fill="#52606d", italic=True))
    return _svg(920, 540, "".join(b))


def class_accounts():
    b = []
    au, _ = table_box(20, 15, 200, "AbstractUser", [], stereo="django.contrib.auth", sections=[["username, password", "first_name, last_name"], ["set_password()", "check_password()"]])
    user, uh = table_box(20, 175, 220, "User", [], sections=[
        ["email : EmailField (unique)", "role : LEADER | MEMBER", "contact_number : CharField", "profile_photo : ImageField"],
        ["__str__()", "get_role_display()"]])
    rf, _ = table_box(320, 15, 220, "RegisterForm", [], stereo="UserCreationForm", sections=[["first_name, last_name, email (required)", "fields: username, …, role"], ["clean_email()"]])
    pf, _ = table_box(320, 175, 220, "ProfileForm", [], stereo="ModelForm", sections=[["name, email, contact_number,", "profile_photo"], ["clean_email()"]])
    views, vh = table_box(620, 15, 230, "accounts.views", [], stereo="module", sections=[["register(request)", "dashboard(request)", "leader_dashboard(request)", "member_dashboard(request)", "profile(request)", "profile_edit(request)"]])
    dec, _ = table_box(620, 220, 230, "role_required(role)", [], stereo="decorator", sections=[["wraps login_required", "redirects wrong role"]])
    b += [au, user, rf, pf, views, dec]
    b.append(ln(130, 175, 130, 128, end="tri"))
    b.append(ln(320, 70, 240, 200, end="open", dashed=True))
    b.append(ln(320, 230, 240, 230, end="open", dashed=True))
    b.append(ln(620, 60, 540, 60, end="open", dashed=True))
    b.append(ln(620, 200, 540, 210, end="open", dashed=True))
    b.append(ln(735, 220, 735, 15 + vh, end="open", dashed=True))
    b.append(t(780, 212, "uses", 10, fill="#52606d"))
    return _svg(870, 330, "".join(b))


def class_projects(focus="project"):
    b = []
    user, uh = table_box(20, 20, 190, "User", [], sections=[["role : LEADER | MEMBER"], ["__str__()"]])
    proj, ph = table_box(280, 20, 220, "Project", [], sections=[
        ["name : CharField(150)", "description : TextField", "owner : FK User", "members : M2M User", "created_at"],
        ["__str__()"]])
    task, th = table_box(580, 20, 260, "Task", [], sections=[
        ["title : CharField(200)", "status : TODO|IN_PROGRESS|DONE", "due_date : DateField", "assigned_to : FK User",
         "created_by : FK User"], ["__str__()"]])
    if focus == "project":
        form, fh = table_box(280, 230, 220, "ProjectForm", [], stereo="ModelForm", sections=[["members : Member users only", "owner (passed in)"], ["clean_name()"]])
        views, vh = table_box(560, 230, 280, "projects.views", [], stereo="module", sections=[["project_list(request)", "project_detail(request, pk)", "project_create(request)", "project_update(request, pk)", "project_delete(request, pk)", "is_member(project, user)"]])
        b.append(ln(390, 230, 390, 20 + ph, end="open", dashed=True))
        b.append(ln(560, 260, 500, 260, end="open", dashed=True))
    else:
        form, fh = table_box(280, 230, 240, "TaskForm", [], stereo="ModelForm", sections=[["assigned_to: project.members", "due_date: date input"], ["clean_title()", "clean_due_date()"]])
        views, vh = table_box(580, 230, 260, "projects.views", [], stereo="module", sections=[["task_create(request, project_pk)", "task_update(request, pk)", "task_delete(request, pk)", "is_member(project, user)"]])
        b.append(ln(520, 240, 600, 20 + th, end="open", dashed=True))
        b.append(ln(580, 280, 520, 280, end="open", dashed=True))
    b += [user, proj, task, form, views]
    b += [ln(210, 50, 280, 50, end=None), t(220, 44, "1", 11), t(270, 44, "*", 12), t(245, 64, "owns", 10, fill="#52606d")]
    b += [ln(210, 90, 280, 90, end=None), t(220, 84, "*", 12), t(270, 84, "*", 12), t(245, 104, "member", 10, fill="#52606d")]
    b += [ln(500, 60, 580, 60, end=None), t(510, 54, "1", 11), t(570, 54, "*", 12)]
    b.append(path(f"M 115 {20 + uh} L 115 205 L 700 205 L 700 {20 + th}", end=None))
    b += [t(123, 20 + uh + 14, "1", 11, anchor="start"), t(708, 20 + th + 14, "*", 12, anchor="start"), t(400, 200, "assigned_to / created_by", 10, fill="#52606d")]
    return _svg(860, 380, "".join(b))


# ---------------------------------------------------------------- Sequence

def sequence(parts, msgs, width=860):
    """parts: list of names. msgs: (from, to, label, kind) kind: 'call' | 'ret' | 'self' | 'note'."""
    n = len(parts)
    gap = width / n
    xs = {p: gap * i + gap / 2 for i, p in enumerate(parts)}
    y0 = 20
    h = 62 + len(msgs) * 32 + 20
    b = []
    for p in parts:
        x = xs[p]
        bw = min(gap - 12, 150)
        b.append(rect(x - bw / 2, y0, bw, 30, fill=HEAD, rx=3))
        b.append(t(x, y0 + 19, p, 11, weight="bold"))
        b.append(ln(x, y0 + 30, x, h - 8, end=None, dashed=True, width=1))
    y = y0 + 58
    for f, to, label, kind in msgs:
        if kind == "self":
            x = xs[f]
            b.append(path(f"M {x} {y - 8} L {x + 34} {y - 8} L {x + 34} {y + 6} L {x + 2} {y + 6}"))
            b.append(t(x + 40, y + 2, label, 10.5, anchor="start"))
        elif kind == "note":
            x = xs[f]
            b.append(rect(x - 4, y - 14, len(label) * 5.6 + 14, 20, fill="#fff8e1", rx=2))
            b.append(t(x + 3, y, label, 10, anchor="start", italic=True))
        else:
            x1, x2 = xs[f], xs[to]
            b.append(ln(x1, y, x2, y, end="arr" if kind == "call" else "open", dashed=(kind == "ret")))
            b.append(t((x1 + x2) / 2, y - 5, label, 10.5))
        y += 32
    return _svg(width, h, "".join(b))


# ---------------------------------------------------------------- Architecture (SDD)

def architecture():
    b = []
    b.append(rect(20, 20, 200, 300, fill=SOFT, rx=6))
    b.append(t(120, 44, "Client", 13, weight="bold"))
    b.append(rect(40, 60, 160, 110, fill="#fff"))
    b += [t(120, 82, "Web browser", 12, weight="bold"), t(120, 102, "HTML pages + forms", 10.5),
          t(120, 118, "inline CSS (base.html)", 10.5), t(120, 134, "session + CSRF cookies", 10.5), t(120, 150, "Desktop or mobile", 10.5)]
    b.append(rect(40, 190, 160, 110, fill="#fff"))
    b += [t(120, 212, "Users", 12, weight="bold"), t(120, 232, "Guest", 10.5), t(120, 248, "Team Leader", 10.5), t(120, 264, "Member", 10.5), t(120, 280, "Administrator", 10.5)]

    b.append(rect(270, 20, 420, 480, fill=SOFT, rx=6))
    b.append(t(480, 44, "Render — Web Service (Python 3.12, free plan)", 13, weight="bold"))
    b.append(rect(290, 60, 380, 34, fill="#fff"))
    b.append(t(480, 82, "gunicorn  (WSGI server: config.wsgi:application)", 11.5))
    b.append(rect(290, 106, 380, 380, fill="#fff"))
    b.append(t(480, 126, "Django 6.1 application (MVT)", 12.5, weight="bold"))
    b.append(rect(305, 138, 350, 70, fill="#f0f4f8"))
    b += [t(480, 156, "Middleware", 11.5, weight="bold"),
          t(480, 174, "Security (HTTPS, HSTS) · WhiteNoise (static files)", 10.5),
          t(480, 190, "Session · CSRF · Authentication · Messages", 10.5)]
    b.append(rect(305, 218, 350, 30, fill="#f0f4f8"))
    b.append(t(480, 238, "URL router: config/urls.py → accounts/ · projects/ · admin/", 10.5))
    b.append(rect(305, 258, 168, 120, fill="#fff"))
    b += [t(389, 276, "accounts app", 11.5, weight="bold"), t(389, 294, "User model", 10.5), t(389, 310, "Register/Profile forms", 10.5),
          t(389, 326, "dashboards, profile views", 10.5), t(389, 342, "role_required decorator", 10.5), t(389, 358, "seed_demo command", 10.5)]
    b.append(rect(487, 258, 168, 120, fill="#fff"))
    b += [t(571, 276, "projects app", 11.5, weight="bold"), t(571, 294, "Project, Task models", 10.5), t(571, 310, "ProjectForm, TaskForm", 10.5),
          t(571, 326, "project & task views", 10.5), t(571, 342, "15 automated tests", 10.5)]
    b.append(rect(305, 388, 168, 40, fill="#fff"))
    b += [t(389, 405, "Django templates", 11, weight="bold"), t(389, 420, "templates/*.html, 404/500", 10)]
    b.append(rect(487, 388, 168, 40, fill="#fff"))
    b += [t(571, 405, "Django ORM", 11, weight="bold"), t(571, 420, "migrations, constraints", 10)]
    b.append(rect(305, 438, 350, 36, fill="#fff"))
    b += [t(480, 455, "Libraries: django-environ · whitenoise · psycopg2-binary · Pillow", 10.5),
          t(480, 469, "Admin site: django.contrib.admin", 10.5)]

    b.append(rect(740, 20, 200, 150, fill=SOFT, rx=6))
    b.append(t(840, 44, "Supabase", 13, weight="bold"))
    b.append(rect(760, 60, 160, 92, fill="#fff"))
    b += [t(840, 82, "PostgreSQL", 12, weight="bold"), t(840, 100, "session pooler", 10.5), t(840, 116, "SSL (sslmode=require)", 10.5), t(840, 132, "users, projects, tasks", 10.5)]
    b.append(rect(740, 190, 200, 130, fill=SOFT, rx=6))
    b.append(t(840, 214, "GitHub", 13, weight="bold"))
    b.append(rect(760, 228, 160, 76, fill="#fff"))
    b += [t(840, 248, "main branch", 11.5, weight="bold"), t(840, 266, "push triggers deploy:", 10.5), t(840, 282, "build.sh (install,", 10.5), t(840, 296, "collectstatic, migrate)", 10.5)]
    b.append(rect(740, 340, 200, 100, fill=SOFT, rx=6))
    b += [t(840, 364, "Environment variables", 12, weight="bold"), t(840, 384, "SECRET_KEY · DEBUG=False", 10.5),
          t(840, 400, "DATABASE_URL", 10.5), t(840, 416, "RENDER_EXTERNAL_HOSTNAME", 10.5)]

    b.append(ln(200, 110, 290, 77, start="arr"))
    b.append(t(245, 84, "HTTPS", 10.5, weight="bold"))
    b.append(ln(670, 300, 760, 110, start="arr"))
    b.append(t(722, 190, "SQL / TLS", 10.5, anchor="end", weight="bold"))
    b.append(ln(760, 265, 690, 265))
    b.append(t(725, 258, "deploy", 10.5))
    b.append(ln(740, 390, 690, 390))
    b.append(t(715, 383, "config", 10.5))
    return _svg(960, 520, "".join(b))
