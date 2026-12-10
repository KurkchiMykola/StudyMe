from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "figures"
OUT.mkdir(parents=True, exist_ok=True)
FONT = Path(r"C:\Windows\Fonts\arial.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")
NAVY = "#172A4A"
BLUE = "#3659A2"
PURPLE = "#6D35D4"
INK = "#1F2937"
MUTED = "#5B6B84"
LINE = "#A8B6CB"
PALE = "#F3F6FB"
WHITE = "#FFFFFF"
GREEN = "#E7F5EF"
LAV = "#F1ECFC"


def font(size, bold=False):
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT), size)


def wrap(draw, text, f, max_width):
    words = text.split()
    lines, line = [], ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=f)[2] <= max_width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def box(draw, rect, title, body="", fill=WHITE, title_size=26, body_size=21, radius=20):
    x1, y1, x2, y2 = rect
    draw.rounded_rectangle(rect, radius=radius, fill=fill, outline=LINE, width=3)
    tf, bf = font(title_size, True), font(body_size)
    ty = y1 + 18
    for line in wrap(draw, title, tf, x2 - x1 - 36):
        draw.text((x1 + 18, ty), line, font=tf, fill=NAVY)
        ty += title_size + 7
    if body:
        ty += 5
        for raw in body.split("\n"):
            for line in wrap(draw, raw, bf, x2 - x1 - 36):
                draw.text((x1 + 18, ty), line, font=bf, fill=INK)
                ty += body_size + 7


def arrow(draw, start, end, label=None, color=BLUE, width=4):
    draw.line([start, end], fill=color, width=width)
    import math
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    size = 14
    points = [end,
              (end[0] - size * math.cos(angle - 0.48), end[1] - size * math.sin(angle - 0.48)),
              (end[0] - size * math.cos(angle + 0.48), end[1] - size * math.sin(angle + 0.48))]
    draw.polygon(points, fill=color)
    if label:
        mx, my = (start[0] + end[0]) // 2, (start[1] + end[1]) // 2
        f = font(17, True)
        bb = draw.textbbox((0, 0), label, font=f)
        draw.rounded_rectangle((mx - 4, my - 3, mx + bb[2] + 8, my + bb[3] + 5), radius=5, fill=WHITE)
        draw.text((mx, my), label, font=f, fill=MUTED)


def path_arrow(draw, points, label=None, color=LINE, width=3):
    draw.line(points, fill=color, width=width, joint="curve")
    a, b = points[-2], points[-1]
    import math
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    size = 14
    tri = [b,
           (b[0] - size * math.cos(angle - 0.48), b[1] - size * math.sin(angle - 0.48)),
           (b[0] - size * math.cos(angle + 0.48), b[1] - size * math.sin(angle + 0.48))]
    draw.polygon(tri, fill=color)
    if label:
        mx, my = points[len(points) // 2]
        f = font(17, True)
        draw.text((mx + 5, my - 25), label, font=f, fill=MUTED, stroke_width=3, stroke_fill=WHITE)


def canvas(size, title):
    img = Image.new("RGB", size, WHITE)
    d = ImageDraw.Draw(img)
    d.text((40, 26), title, font=font(31, True), fill=NAVY)
    return img, d


def architecture():
    img, d = canvas((1400, 900), "Архітектура вебзастосунку StudyMe")
    box(d, (40, 150, 330, 400), "Frontend", "React + TypeScript\nReact Router\nФункціональні сторінки", fill=PALE)
    box(d, (390, 150, 680, 400), "Клієнт API", "Axios\nTanStack Query\nJWT access у пам'яті", fill=LAV)
    box(d, (740, 110, 1080, 445), "Django REST", "DRF serializers\npermissions\nHTTP views\nJSON API", fill=PALE)
    box(d, (1130, 120, 1360, 440), "PostgreSQL", "Django ORM\nтранзакції\nобмеження\nіндекси", fill=GREEN)
    box(d, (760, 550, 1080, 760), "Сервіс планування", "ORM → dataclasses\nвиклик оптимізатора\nзбереження чернетки", fill=LAV)
    box(d, (390, 550, 690, 760), "Ізольований модуль", "PuLP ILP\nслоти 30 хв\nCBC solver\nбез Django / БД", fill=GREEN)
    arrow(d, (330, 275), (390, 275), "HTTP")
    arrow(d, (680, 275), (740, 275), "REST/JSON")
    arrow(d, (1080, 275), (1130, 275), "ORM")
    arrow(d, (910, 445), (910, 550), "сервісний виклик")
    path_arrow(d, [(850, 760), (850, 810), (540, 810), (540, 760)])
    arrow(d, (1080, 680), (1235, 440), "запис результату")
    d.text((45, 855), "Математичний модуль працює з типовими Python-структурами та окремо від HTTP і сховища.", font=font(20), fill=MUTED)
    img.save(OUT / "architecture.png")


def er():
    img, d = canvas((1580, 1220), "Концептуальна ER-діаграма за моделями Django")
    # A two-row layout avoids crossing FK connectors. Ownership relations are
    # summarized explicitly below the cards; visible arrows show key relations.
    arrow(d, (340, 210), (360, 210), color=LINE, width=3)
    arrow(d, (960, 235), (980, 235), color=LINE, width=3)
    path_arrow(d, [(1125, 360), (1125, 425), (950, 425), (950, 480)], "task 1 — N")
    path_arrow(d, [(1430, 360), (1430, 430), (1150, 430), (1150, 600)], "plan 1 — N")
    path_arrow(d, [(340, 340), (340, 800), (1380, 800), (1380, 750)], "actor 1 — N")
    box(d, (40, 100, 340, 360), "User", "email (unique)\nfirst_name, last_name\ndate_joined\nis_active / is_staff\nis_superuser / auth_version", fill=PALE, body_size=18)
    box(d, (360, 100, 660, 360), "UserProfile", "user (OneToOne)\ntimezone\nmax_daily_minutes\nmax_session_minutes\ndefault weights", fill=LAV, body_size=18)
    box(d, (680, 100, 960, 360), "Subject", "user (FK)\nname, teacher\ndescription, color\ncreated_at / updated_at", fill=PALE, body_size=18)
    box(d, (980, 100, 1280, 360), "Task", "user / subject (FK)\ntitle, description\nremaining minutes\npriority, deadline, status\ncreated_at / updated_at", fill=GREEN, body_size=18)
    box(d, (1300, 100, 1560, 360), "StudyPlan", "user (FK)\nperiod, status\noptimizer_status\nobjective_value\nsettings / summary", fill=LAV, body_size=18)
    box(d, (40, 480, 340, 750), "AvailabilityRule", "user (FK)\nweekday, start_time\nend_time, is_active\nповторюваний інтервал", fill=PALE, body_size=18)
    box(d, (360, 480, 680, 750), "AvailabilityException", "user (FK)\ndate, time range, type\nis_all_day, description\nreplace / add / block", fill=LAV, body_size=18)
    box(d, (760, 480, 1150, 750), "StudySession", "user / task (FK)\nplan (nullable FK)\nstart_at / end_at\nactual_duration_minutes\nstatus, source, notes", fill=GREEN, body_size=18)
    box(d, (1190, 480, 1560, 750), "AdminAuditLog", "actor (nullable FK)\nactor snapshot\ntarget ID/email snapshot\naction, reason, details\ncreated_at; immutable", fill=PALE, body_size=18)
    box(d, (40, 880, 1560, 1130), "Зв’язки та правила володіння", "User 1—1 UserProfile; User 1—N Subject, Task, AvailabilityRule, AvailabilityException, StudyPlan і StudySession.\nSubject 1—N Task; Task 1—N StudySession; StudyPlan 1—N StudySession (FK необов’язковий).\nAdminAuditLog.actor — необов’язковий FK із SET_NULL; ID та email цілі зберігаються як snapshots без FK.\nСесія містить user FK для прямої ізоляції; зв’язки Subject → Task → StudySession додатково перевіряють одного власника.", fill=PALE, title_size=24, body_size=19)
    d.text((45, 1160), "Фактичні політики видалення визначені моделями й сервісами; цільовий audit snapshot зберігається після видалення облікового запису.", font=font(18), fill=MUTED)
    img.save(OUT / "database-er.png")


def optimization():
    img, d = canvas((1420, 980), "Потік оптимізації навчального плану")
    box(d, (40, 150, 350, 370), "Вхідні дані", "Завдання й дедлайни\nГрафік та винятки\nЛіміти профілю\nФіксовані сесії", fill=PALE)
    box(d, (420, 150, 720, 370), "Часова сітка", "Локальний часовий пояс\n30 хвилин / слот\nДедлайн та доступність\nВиключення конфліктів", fill=LAV)
    box(d, (800, 150, 1100, 370), "ILP / PuLP", "xᵢₜ — призначення\nzᵢ — повнота\nЦільова функція\nЛінійні обмеження", fill=GREEN)
    box(d, (1170, 150, 1380, 370), "CBC", "Solver\nOptimal / Feasible\nInfeasible /\nNot Solved", fill=PALE)
    box(d, (260, 550, 590, 790), "Перевірка", "Накладання\nДедлайни\nДенний ліміт\nПерерви / залишок", fill=PALE)
    box(d, (700, 550, 1030, 790), "Результат", "Повні / часткові\nНезаплановані\nДіагностика\nСесії й навантаження", fill=LAV)
    box(d, (1130, 550, 1380, 790), "StudyPlan draft", "Сесії збережені\nяк чернетка\nАктивація окремо\nза дією людини", fill=GREEN)
    arrow(d, (350, 260), (420, 260))
    arrow(d, (720, 260), (800, 260))
    arrow(d, (1100, 260), (1170, 260))
    arrow(d, (1275, 370), (450, 550))
    arrow(d, (590, 670), (700, 670))
    arrow(d, (1030, 670), (1130, 670))
    d.text((48, 870), "Якщо solver не повернув допустимий статус, навчальні сесії не створюються.", font=font(22, True), fill=MUTED)
    img.save(OUT / "optimization-flow.png")


def activity():
    img, d = canvas((1260, 1140), "Діаграма діяльності: генерація та активація плану")
    box(d, (370, 100, 890, 215), "Користувач задає період та параметри", fill=PALE)
    box(d, (370, 280, 890, 405), "Backend перевіряє запит і власника даних", fill=LAV)
    box(d, (370, 470, 890, 600), "Побудова слотів і запуск PuLP / CBC", fill=GREEN)
    box(d, (430, 660, 830, 770), "Solver повернув допустимий результат?", fill=PALE)
    box(d, (40, 870, 430, 1010), "Ні: повернути статус і діагностику; сесії не зберігати", fill=LAV, body_size=20)
    box(d, (470, 870, 850, 1010), "Так: записати StudyPlan зі статусом draft і сесії", fill=GREEN, body_size=20)
    box(d, (900, 870, 1220, 1010), "Після підтвердження: транзакційно активувати", fill=PALE, body_size=20)
    arrow(d, (630, 215), (630, 280))
    arrow(d, (630, 405), (630, 470))
    arrow(d, (630, 600), (630, 660))
    arrow(d, (500, 770), (260, 870), "ні")
    arrow(d, (750, 770), (660, 870), "так")
    arrow(d, (850, 940), (900, 940))
    d.text((42, 1060), "Попередній активний план залишається чинним, доки нова чернетка не пройде окрему активацію.", font=font(20), fill=MUTED)
    img.save(OUT / "activity-plan.png")


def sequence():
    img, d = canvas((1540, 1190), "Діаграма послідовностей: побудова навчального плану")
    xs = [120, 390, 660, 930, 1200, 1450]
    labels = ["React", "DRF", "Plan service", "Availability", "PuLP / CBC", "PostgreSQL"]
    for x, label in zip(xs, labels):
        d.rounded_rectangle((x - 90, 90, x + 90, 165), radius=14, fill=PALE, outline=LINE, width=2)
        tw = d.textbbox((0, 0), label, font=font(20, True))[2]
        d.text((x - tw // 2, 112), label, font=font(20, True), fill=NAVY)
        d.line((x, 165, x, 1110), fill=LINE, width=2)
    events = [
        (205, 0, 1, "POST optimize + JWT"),
        (280, 1, 2, "валідація, профіль, задачі"),
        (355, 2, 3, "розрахунок доступності"),
        (430, 3, 5, "читання правил і винятків"),
        (505, 5, 3, "інтервали доступності"),
        (580, 2, 5, "ручні сесії та дані задач"),
        (655, 2, 4, "OptimizationInput dataclasses"),
        (730, 4, 2, "OptimizationResult / status"),
        (805, 2, 5, "atomic create draft + sessions"),
        (880, 5, 2, "збережені записи"),
        (955, 2, 1, "DTO з результатом"),
        (1030, 1, 0, "JSON response"),
    ]
    for y, a, b, label in events:
        arrow(d, (xs[a], y), (xs[b], y), label, width=3)
    img.save(OUT / "sequence-plan.png")


def admin_flow():
    img, d = canvas((1390, 980), "Адміністративна дія: перевірки та аудит")
    box(d, (50, 150, 360, 330), "Адміністратор", "JWT-запит\nЦільовий account ID\nПричина (для блокування)", fill=PALE)
    box(d, (450, 150, 780, 330), "Backend permission", "is_active\nis_staff / is_superuser\nDjango permission\nдії та цілі", fill=LAV)
    box(d, (880, 150, 1320, 330), "Обмеження ролі", "самоблокування\nзахист суперкористувача\nостанній superuser\nпідтверджений email", fill=PALE)
    box(d, (250, 500, 630, 690), "Транзакція", "Зміна облікового запису\nревокація refresh token\nзбільшення auth_version", fill=GREEN)
    box(d, (780, 500, 1190, 690), "AdminAuditLog", "actor + snapshot\ntarget ID/email snapshot\naction, reason, details\ncreated_at; append-only", fill=LAV)
    box(d, (470, 790, 900, 900), "JSON result або контрольована 4xx помилка", fill=PALE)
    arrow(d, (360, 240), (450, 240))
    arrow(d, (780, 240), (880, 240))
    arrow(d, (1100, 330), (480, 500), "дозволено")
    arrow(d, (630, 600), (780, 600), "запис події")
    arrow(d, (975, 690), (690, 790))
    d.text((50, 940), "Frontend-обмеження доповнюють, але не замінюють серверну авторизацію.", font=font(20), fill=MUTED)
    img.save(OUT / "admin-flow.png")


def project_tree():
    img, d = canvas((1500, 1050), "Фрагмент дерева репозиторію StudyMe")
    rows = [
        (0, "StudyMe/"), (1, "AGENTS.md, README.md, .env.example"),
        (1, "backend/"), (2, "config/ — settings, urls, ASGI/WSGI"),
        (2, "apps/accounts/ — User, профіль, JWT"), (2, "apps/subjects/ — Subject"),
        (2, "apps/tasks/ — Task"), (2, "apps/availability/ — правила та винятки"),
        (2, "apps/planning/ — StudyPlan, StudySession"),
        (3, "optimization/ — типи, слоти, PuLP, solver, results"),
        (2, "apps/analytics/ — агрегати та звіти"),
        (2, "apps/adminpanel/ — admin API, permissions, audit"),
        (2, "apps/common/ — health, pagination, seed_demo"),
        (1, "frontend/src/"), (2, "api/ — Axios-клієнт"),
        (2, "features/ — auth, admin, calendar, optimization"),
        (2, "components/ — спільні компоненти та Layout"),
        (2, "pages/ — сторінки React Router"),
        (1, "docs/ — архітектура, API, БД, модель, roadmap"),
    ]
    y = 100
    for level, text in rows:
        x = 70 + level * 48
        color = NAVY if level < 2 else INK
        d.text((x, y), ("├── " if level else "") + text, font=font(22, level < 2), fill=color)
        y += 46
    img.save(OUT / "repository-tree.png")


def redact(path, regions):
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    for rect, label in regions:
        d.rectangle(rect, fill=WHITE)
        f = font(16, True)
        d.text((rect[0] + 8, rect[1] + 5), label, font=f, fill=MUTED)
    im.save(path)


if __name__ == "__main__":
    architecture(); er(); optimization(); activity(); sequence(); admin_flow(); project_tree()
    redact(OUT / "admin-users.png", [
        ((135, 440, 360, 493), "дані приховано"),
        ((135, 505, 360, 563), "дані приховано"),
    ])
    redact(OUT / "admin-audit-log.png", [
        ((595, 350, 840, 410), "адреса прихована"),
        ((840, 350, 1160, 410), "адреса прихована"),
        ((1160, 350, 1450, 410), "причину приховано"),
    ])
    print(f"Created technical figures and anonymized genuine UI screenshots in {OUT}")
