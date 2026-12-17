"""Builds the AttendIQ final presentation (4 slides, our own style; the course template is the reference for what
each slide must cover). Run: python presentation/build_own.py [output name]

Inputs (see presentation/README.md): build/architecture.png, build/shots/liveview.png,
build/own/{logo,qr_portal}.png, build/own/icons/*.png (lucide icons, the template's icon set),
documentary/AttendIQ_documentary_90s.mp4.
Numbers on the results slide come from docs/ATTENDANCE_EVALUATION.md (measured runs, Dec 4-7).
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).parent
B, OWN = HERE / "build", HERE / "build" / "own"
ICONS = OWN / "icons"
VIDEO = HERE.parent / "documentary" / "AttendIQ_documentary_90s.mp4"
OUT = HERE / (sys.argv[1] if len(sys.argv) > 1 else "AttendIQ_final_presentation.pptx")

REPO = "https://github.com/mdmahi1212/ATTENDIQ"
PORTAL = "https://attendiq-rho.vercel.app"
FONT = "Segoe UI"
TOTAL = 4
DEMO_AT = "1:03"  # where the live demo class starts in the video (scene starts of the 1:30 cut)
TIMELINE = (("0:00", "the problem, the idea"), ("0:12", "architecture, door, room"),
            ("0:31", "verify, exits, anti-cheating"), (DEMO_AT, "live demo class"), ("1:24", "the result"))


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


NAVY, NAVY2, INDIGO, CYAN = rgb("12142B"), rgb("1E2148"), rgb("4F46E5"), rgb("5EE0F0")
BG, CARD, LINE, INK, MUTED = rgb("F4F5FA"), rgb("FFFFFF"), rgb("E1E3EE"), rgb("1F2333"), rgb("5F6478")
TINT, SOFT, LILAC = rgb("ECEBFE"), rgb("B9BCE6"), rgb("E4E2FF")

TUSHAR = ("Mohammad Mahi Imran Tushar", "24013610")
FAHIM = ("Fahimur Rahman", "[Student ID]")


# ----------------------------------------------------------------- helpers
def background(slide, color: RGBColor) -> None:
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color


def box(slide, x, y, w, h, fill: RGBColor | None = CARD, line: RGBColor | None = LINE, radius=0.05,
        shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(0.75)
    s.shadow.inherit = False
    return s


def text(slide, x, y, w, h, runs, size=13, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         spacing=0, name: str = ""):
    """runs: str, or list of paragraphs; a paragraph is a str or a list of (text, {opts}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, para in enumerate(runs if isinstance(runs, list) else [runs]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if spacing:
            p.space_after = Pt(spacing)
        for t, o in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = t
            f = r.font
            f.name, f.size = FONT, Pt(o.get("size", size))
            f.bold, f.color.rgb = o.get("bold", bold), o.get("color", color)
            if "link" in o:  # link the whole box: a run hyperlink takes the theme's dark link colour
                tb.click_action.hyperlink.address = o["link"]
                f.underline = True
    if name:
        tb.name = name
    return tb


def picture(slide, path: Path, x, y, w=None, h=None, border=True, name=""):
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    if border:
        pic.line.color.rgb = LINE
        pic.line.width = Pt(0.75)
    if name:
        pic.name = name
    return pic


def icon(slide, name: str, x, y, d=0.5, fill=INDIGO, white=True, pad=0.25) -> None:
    """A lucide icon in a filled circle (the template's look)."""
    box(slide, x, y, d, d, fill=fill, line=None, shape=MSO_SHAPE.OVAL)
    i = d * (1 - 2 * pad)
    picture(slide, ICONS / f"{name}_{'w' if white else 'i'}.png", x + d * pad, y + d * pad, i, i, border=False,
            name=f"{name} icon")


def aspect(path: Path) -> float:
    im = cv2.imread(str(path))
    return im.shape[1] / im.shape[0]


def chrome(slide, n: int, section: str, title: str) -> None:
    """Content slide frame: logo, section label, title, footer (as in the template) and the slide number."""
    background(slide, BG)
    picture(slide, OWN / "logo.png", 0.6, 0.36, 0.38, 0.38, border=False)
    text(slide, 1.06, 0.39, 3, 0.35, [[("AttendIQ", {"bold": True, "size": 14})]])
    text(slide, 6.73, 0.43, 6.0, 0.3, f"SLIDE {n} OF {TOTAL} · {section}", size=11, color=INDIGO, bold=True,
         align=PP_ALIGN.RIGHT)
    text(slide, 0.6, 0.82, 12.1, 0.6, title, size=28, bold=True, name="Title")
    text(slide, 0.6, 7.08, 9, 0.25, [[("Internet of Things (IoT) · AttendIQ · ", {}),
                                      (REPO.removeprefix("https://"), {"link": REPO})]], size=10, color=MUTED)
    text(slide, 10.73, 7.08, 2, 0.25, f"{n} / {TOTAL}", size=10, color=MUTED, align=PP_ALIGN.RIGHT)


def card(slide, x, y, w, h, heading: str, body, size=12, fill=CARD, spacing=5, ico: str | None = None):
    box(slide, x, y, w, h, fill=fill)
    hx = x + 0.28
    if ico:
        icon(slide, ico, x + 0.24, y + 0.18, d=0.42)
        hx = x + 0.78
    text(slide, hx, y + 0.24, w - (hx - x) - 0.28, 0.35, heading, size=15, bold=True)
    text(slide, x + 0.28, y + 0.74, w - 0.56, h - 0.86, body, size=size, spacing=spacing)


def notes(slide, t: str) -> None:
    slide.notes_slide.notes_text_frame.text = t


def b(label: str, rest: str, **o) -> list:
    """A paragraph with a bold label."""
    return [(label, {**o, "bold": True}), (rest, o)]


# ----------------------------------------------------------------- slide 1: team and problem
def s_intro(prs) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, NAVY)
    picture(s, OWN / "logo.png", 0.7, 0.6, 0.85, 0.85, border=False)
    text(s, 1.75, 0.5, 6, 0.8, "AttendIQ", size=42, bold=True, color=CARD)
    text(s, 1.78, 1.22, 6.5, 0.4, "Smart classroom attendance with IoT and edge AI", size=16, color=SOFT)
    text(s, 7.6, 0.66, 5.03, 0.3, "Internet of Things · Final project · Week 15", size=12, color=SOFT,
         align=PP_ALIGN.RIGHT)
    text(s, 0.7, 1.95, 6.9, 1.3, "AttendIQ takes attendance by itself. A door camera and a room camera, with AI on a "
                                "classroom laptop, check who is really in the room. Professors, students and admins "
                                "see the result live in our web portals.", size=17, color=CARD)
    flow = (("Camera", "Cameras", "door + room"), ("Cpu", "Edge AI", "faces, people"),
            ("Cloud", "Cloud", "rules, records"), ("LayoutDashboard", "Portals", "live results"))
    fx, fw, gap = 0.7, 1.55, 0.23
    for i, (ico, head, sub) in enumerate(flow):
        x = fx + i * (fw + gap)
        box(s, x, 3.4, fw, 0.82, fill=NAVY2, line=None, radius=0.12)
        picture(s, ICONS / f"{ico}_w.png", x + 0.14, 3.6, 0.4, 0.4, border=False)
        text(s, x + 0.62, 3.5, fw - 0.66, 0.3, head, size=13, bold=True, color=CARD)
        text(s, x + 0.62, 3.8, fw - 0.66, 0.3, sub, size=10, color=SOFT)
        if i < len(flow) - 1:
            text(s, x + fw, 3.58, gap, 0.4, "›", size=18, bold=True, color=CYAN, align=PP_ALIGN.CENTER)
    lw = 4.75
    lh = lw / aspect(B / "shots" / "liveview.png")
    picture(s, B / "shots" / "liveview.png", 7.88, 2.0, lw, lh, border=False, name="Live AI view")
    text(s, 7.88, 2.0 + lh + 0.08, lw, 0.3, "Our live AI view: door camera (left), room camera (right)", size=10.5,
         color=SOFT)
    cw, cy, ch = 3.83, 4.42, 2.0
    cards = (
        ("Users", "TEAM", [b("Team name: ", "AttendIQ"), b("Type: ", "Pair"),
                           [(f"{TUSHAR[0]} · {TUSHAR[1]}", {})],
                           [(f"{FAHIM[0]} · ", {}), (FAHIM[1], {"color": rgb("F5B44A")})]]),
        ("TriangleAlert", "PROBLEM", [b("User: ", "university professors and their students"),
                                      b("Problem: ", "taking attendance by hand is slow, and today's phone check-in "
                                                     "apps are easy to cheat")]),
        ("Target", "WHY IT MATTERS", [
            b("Roll call is slow: ", "2–15 min of every class (APS Observer)"),
            b("Phone apps are unreliable: ", "GPS or Bluetooth shows where a phone is, not who sits there"),
            b("Cheating is easy: ", "a friend answers or carries your phone"),
        ]),
    )
    for i, (ico, head, body) in enumerate(cards):
        x = 0.7 + i * (cw + 0.25)
        box(s, x, cy, cw, ch, fill=NAVY2, line=None)
        picture(s, ICONS / f"{ico}_w.png", x + 0.25, cy + 0.2, 0.28, 0.28, border=False)
        text(s, x + 0.62, cy + 0.2, cw - 0.9, 0.3, [[(head, {"bold": True, "color": CYAN, "size": 11})]])
        text(s, x + 0.25, cy + 0.6, cw - 0.5, ch - 0.66, body, size=11.5, color=CARD, spacing=3)
    text(s, 0.7, 6.72, 5.0, 0.3, [[("GitHub  ", {"bold": True, "color": CYAN}),
                                   (REPO.removeprefix("https://"), {"link": REPO, "color": CARD})]], size=12)
    text(s, 5.9, 6.72, 4.0, 0.3, [[("Portal  ", {"bold": True, "color": CYAN}),
                                   (PORTAL.removeprefix("https://"), {"link": PORTAL, "color": CARD})]], size=12)
    box(s, 11.78, 6.5, 0.85, 0.85, fill=CARD, line=None, radius=0.08)
    picture(s, OWN / "qr_portal.png", 11.83, 6.55, 0.75, 0.75, border=False, name="Portal QR code")
    text(s, 10.0, 6.75, 1.65, 0.3, "scan for the portal", size=10, color=SOFT, align=PP_ALIGN.RIGHT)
    notes(s, "0:00-0:30. Say the team and both names first. The user is a professor. Roll call costs 2 to 15 minutes "
             "a class, phone check-in apps only prove where a phone is, and a friend can cheat for you. AttendIQ uses "
             "a door camera, a room camera and AI on a classroom laptop to see who is really in the room, and shows "
             "it live in the portals. The picture is our real live AI view.")


# ----------------------------------------------------------------- slide 2: system
PIPE = (  # the template's five boxes, with our details
    ("Database", "Data", "cameras + phones", "Door camera aimed at the door, room camera facing the seats. "
                                                "Students' phones verify with face + liveness."),
    ("Cloud", "MQTT", "campus/B204/…", "Only small JSON events, never video (QoS 1). An offline outbox resends "
                                       "after a Wi-Fi drop."),
    ("Activity", "Detector", "InsightFace + YOLO11x", "On the laptop GPU: two face models must agree, plus "
                                                      "anti-spoof. YOLO counts people, body tracks see exits."),
    ("Lightbulb", "AI agent", "Qwen 2.5 3B (Ollama)", "After class it reviews the event log, writes a summary "
                                                      "and suggests corrections."),
    ("Zap", "Action", "mark · LED · push", "SQL rules mark present, late, absent, left early. Door LED, "
                                           "“verify now” push, live dashboard."),
)
LAYERS = (("Camera", "1 · Devices", "cameras, ESP32 LED, phones"),
          ("Wifi", "2 · Connectivity", "Wi-Fi, MQTT (Mosquitto)"),
          ("Cpu", "3 · Edge computing", "laptop GPU runs the AI"),
          ("HardDrive", "4 · Data accumulation", "Supabase Postgres + pgvector"),
          ("Workflow", "5 · Data abstraction", "SQL rule engine, views"),
          ("LayoutDashboard", "6 · Application", "admin, professor, student portals"),
          ("Users", "7 · Collaboration", "professor review, appeals, audit"))


def s_how(prs) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    chrome(s, 2, "SYSTEM", "How AttendIQ works")
    # row 1: the pipeline, left to right (template boxes)
    n, gap, y, h = len(PIPE), 0.3, 1.5, 2.12
    w = (12.13 - (n - 1) * gap) / n
    for i, (ico, head, sub, detail) in enumerate(PIPE):
        x = 0.6 + i * (w + gap)
        box(s, x, y, w, h)
        icon(s, ico, x + 0.2, y + 0.2, d=0.52)
        text(s, x + 0.84, y + 0.2, w - 0.9, 0.52, head, size=15, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, x + 0.2, y + 0.84, w - 0.4, 0.3, sub, size=10.5, bold=True, color=INDIGO)
        text(s, x + 0.2, y + 1.12, w - 0.4, h - 1.18, detail, size=10.5, color=MUTED)
        if i < n - 1:
            arrow = box(s, x + w + 0.06, y + h / 2 - 0.12, gap - 0.12, 0.24, fill=INDIGO, line=None,
                        shape=MSO_SHAPE.CHEVRON)
            arrow.name = "arrow"
    # row 2: architecture diagram + the Cisco layers
    ry = y + h + 0.25
    ah = 6.95 - ry
    aw = ah * aspect(B / "architecture.png")
    picture(s, B / "architecture.png", 0.6, ry, aw, ah, name="Architecture diagram")
    lx = 0.6 + aw + 0.3
    lw = 12.73 - lx
    text(s, lx, ry, lw, 0.3, [[("Cisco 7-layer IoT model", {"bold": True, "size": 14}),
                              ("   no single signal decides", {"color": MUTED, "size": 11})]])
    cols, cg, rg = 2, 0.15, 0.08
    tw = (lw - cg) / cols
    th = (6.95 - (ry + 0.42) - 3 * rg) / 4
    for i, (ico, head, sub) in enumerate(LAYERS):
        c, r = i % cols, i // cols
        x, yy = lx + c * (tw + cg), ry + 0.42 + r * (th + rg)
        box(s, x, yy, tw, th, fill=CARD, radius=0.1)
        icon(s, ico, x + 0.12, yy + (th - 0.42) / 2, d=0.42, fill=TINT, white=False)
        text(s, x + 0.66, yy + 0.07, tw - 0.75, 0.25, head, size=11.5, bold=True)
        text(s, x + 0.66, yy + 0.32, tw - 0.75, 0.25, sub, size=10, color=MUTED)
    x, yy = lx + (tw + cg), ry + 0.42 + 3 * (th + rg)
    box(s, x, yy, tw, th, fill=INDIGO, line=None, radius=0.1)
    text(s, x + 0.15, yy, tw - 0.3, th, "door + room camera + phone proof are combined", size=10.5, bold=True,
         color=CARD, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
    notes(s, "0:30-1:00. Top row, left to right: data from two cameras and the students' phones, small events over "
             "MQTT, the detector on the laptop GPU, the local AI agent, and the action: SQL rules mark attendance, "
             "the door LED and the push. Bottom: our architecture diagram and how it maps to the Cisco 7 layers.")


# ----------------------------------------------------------------- slide 3: demo + key facts
MODELS = (  # every model in the system (apps/edge, apps/face-api, apps/web) + the coding assistant
    ("SCRFD det_10g", "face detection (InsightFace)"),
    ("ArcFace w600k_r50", "face ID, model 1 (buffalo_l)"),
    ("glintr100 (antelopev2)", "face ID, model 2: both must agree"),
    ("InsightFace liveness.onnx", "photo / screen anti-spoof"),
    ("YOLO11x (YOLOv8n fallback)", "person detection + count"),
    ("BoT-SORT + ReID", "body tracks: who walks out"),
    ("MediaPipe Face Landmarker", "phone liveness: blink, turn"),
    ("Qwen 2.5 3B · Ollama", "AI review agent (Qwen 3.5 9B tested)"),
    ("Claude Code", "coding assistant: helped build it"),
    ("Microsoft Andrew voice", "narration of our demo video"),
)


def s_demo(prs) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    chrome(s, 3, "DEMO", "Live demo and key facts")
    vx, vy, vw = 0.6, 1.5, 6.45
    vh = vw * 9 / 16
    poster = OWN / "poster.jpg"
    m, sec = DEMO_AT.split(":")
    cap = cv2.VideoCapture(str(VIDEO))
    cap.set(cv2.CAP_PROP_POS_MSEC, (int(m) * 60 + int(sec) + 4) * 1000)  # the live AI view in the demo part
    cv2.imwrite(str(poster), cap.read()[1])
    movie = s.shapes.add_movie(str(VIDEO), Inches(vx), Inches(vy), Inches(vw), Emu(int(Inches(vw) * 9 / 16)),
                               poster_frame_image=str(poster), mime_type="video/mp4")
    movie.name = "Demo video (1:30)"
    for v in s._element.iter("{http://schemas.openxmlformats.org/presentationml/2006/main}video"):
        v.set("fullScrn", "1")  # Playback > Play Full Screen
    text(s, vx, vy + vh + 0.1, vw, 0.3, [[("▶ Demo video, 1:30  ", {"bold": True, "color": INDIGO}),
                                         (f"click: full screen · Esc returns · live demo from {DEMO_AT}",
                                          {"color": MUTED})]], size=11)
    ty, gap = vy + vh + 0.55, 0.1
    tw = (vw - 4 * gap) / 5
    th = 6.95 - ty
    for i, (at, what) in enumerate(TIMELINE):
        x = vx + i * (tw + gap)
        live = at == DEMO_AT
        box(s, x, ty, tw, th, fill=INDIGO if live else TINT, line=None, radius=0.1)
        text(s, x + 0.1, ty + 0.1, tw - 0.2, 0.25, at, size=11, bold=True, color=CARD if live else INDIGO)
        text(s, x + 0.1, ty + 0.38, tw - 0.2, th - 0.42, what, size=10, color=CARD if live else INK)
    kx, kw = vx + vw + 0.3, 12.73 - (vx + vw + 0.3)
    card(s, kx, 1.5, kw, 2.55, "Key facts", [
        b("Dataset: ", "our own: 8 enrolled students' faces (512-d vectors), a recorded 7-min two-camera class, "
                       "a 30-student simulator"),
        b("AI agent: ", "Qwen 2.5 3B on the laptop GPU. After class it reads the event log, writes a summary for "
                        "the professor and admin, and flags doubtful students with a suggested fix and confidence."),
        b("Agent tools: ", "read-only. It could apply fixes itself (auto-apply ≥ 0.98), but that is off: a small "
                           "model still makes mistakes."),
        b("When a human decides: ", "every attendance change, needs-review cases, appeals (audit log)"),
    ], size=10.5, spacing=4, ico="Bot")
    my = 4.2
    box(s, kx, my, kw, 6.95 - my)
    icon(s, "Cpu", kx + 0.24, my + 0.16, d=0.42)
    text(s, kx + 0.78, my + 0.22, kw - 1.0, 0.35, "AI models we use", size=15, bold=True)
    cols, rows = 2, (len(MODELS) + 1) // 2
    cw = (kw - 0.56 - 0.2) / cols
    rh = (6.95 - my - 0.75 - 0.1) / rows
    for i, (name, role) in enumerate(MODELS):
        c, r = i // rows, i % rows
        x, y = kx + 0.28 + c * (cw + 0.2), my + 0.72 + r * rh
        text(s, x, y, cw, rh, [[(name, {"bold": True, "size": 10})], [(role, {"color": MUTED, "size": 9.5})]])
    notes(s, f"1:00-2:35, the video plays full screen. It shows the idea, then from {DEMO_AT} our live demo class: "
             "the live AI view, the professor dashboard and the final result. Key facts: our own data; the local Qwen "
             "agent writes a summary and suggests fixes; it could apply them itself, but we keep that off because a "
             "small model still makes mistakes, so a person decides. Bottom right: every AI model in the system, and "
             "Claude Code, which helped us build it.")


# ----------------------------------------------------------------- slide 4: results and lessons
RUNS = (5, 5, 7, 8, 7, 8, 8, 7, 8, 8, 8)  # docs/ATTENDANCE_EVALUATION.md, runs in order (Dec 4-7)


def s_results(prs) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    chrome(s, 4, "RESULTS", "Results and lessons")
    lx, lw, rx, rw = 0.6, 5.7, 6.55, 6.18
    box(s, lx, 1.5, lw, 2.6, fill=INDIGO, line=None)
    text(s, lx + 0.3, 1.66, 2.2, 0.3, [[("RESULT", {"bold": True, "color": rgb("D9D6FF"), "size": 11})]])
    text(s, lx + 0.3, 1.88, 2.4, 0.9, "100%", size=46, bold=True, color=CARD)
    text(s, lx + 0.3, 2.8, 2.15, 1.2, "8 of 8 students judged correctly in our recorded 7-min class, on each of the "
                                      "last 3 runs", size=11, color=LILAC)
    cd = CategoryChartData()
    cd.categories = [str(i + 1) for i in range(len(RUNS))]
    cd.add_series("Correct (of 8)", RUNS)
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(lx + 2.55), Inches(1.66), Inches(3.0),
                            Inches(2.35), cd)
    ch = gf.chart
    ch.has_legend = False
    ch.has_title = True
    ch.chart_title.text_frame.text = "correct per test run, as we fixed bugs"
    tr = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    tr.size, tr.color.rgb, tr.name, tr.bold = Pt(10), LILAC, FONT, False
    plot = ch.plots[0]
    plot.gap_width = 45
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.position = XL_LABEL_POSITION.INSIDE_END
    dl.font.size, dl.font.color.rgb, dl.font.name, dl.font.bold = Pt(9), INDIGO, FONT, True
    ser = plot.series[0]
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = CARD
    va = ch.value_axis
    va.minimum_scale, va.maximum_scale = 0, 8
    va.visible = False
    va.has_major_gridlines = False
    ca = ch.category_axis
    ca.tick_labels.font.size, ca.tick_labels.font.color.rgb = Pt(9), rgb("D9D6FF")
    ca.format.line.color.rgb = rgb("8E87F0")
    card(s, lx, 4.28, lw, 2.14, "Working now", [
        b("Every student found: ", "door + room camera together, 0 wrong names"),
        b("Fair exits: ", "the face must confirm who left; unclear cases go to the professor"),
        b("No cheating: ", "photos and screens are rejected (0 of 59 printed-photo frames passed)"),
        b("Fast and reliable: ", "0.99 s from the door to \"present\"; 112/112 events kept after a network drop"),
    ], size=11, spacing=4, ico="ShieldCheck")
    card(s, rx, 1.5, rw, 2.12, "What the AI got wrong, and what we fixed", [
        b("Qwen (our agent): ", "as a small local model it sometimes gave wrong suggestions (e.g. jidan → present) "
                                "or broken output. So it only summarises and recommends: no admin power."),
        b("Swapped body tracks: ", "an exit was blamed on the wrong student (Fahad absent when Nahid left). Fixed: "
                                   "the face must confirm the body, unclear exits go to review."),
        b("Hidden faces: ", "caps and turned heads beat the door camera. Fixed: the room camera checks every 5 s."),
    ], size=10.5, spacing=3, ico="ShieldCheck")
    card(s, rx, 3.8, rw, 2.62, "Who did what", [
        b("Tushar: ", "Cisco 7-layer architecture; edge AI (face recognition, YOLO counting, BoT-SORT exit "
                      "tracking); MQTT ingest + offline outbox; FastAPI face service; Supabase schema, RLS + SQL "
                      "rule engine; Next.js API routes (edge events, verify, enroll) + live professor dashboard and "
                      "class report; local Qwen AI review; live AI view; simulator + tests; documentary video"),
        b("Fahimur: ", "project idea; Next.js admin, professor + student portals; PWA + Web Push; login + appeals; "
                       "MediaPipe liveness + face enrollment; room QR, GPS + seat tap; notification inbox; reports + "
                       "CSV/PDF export; Playwright end-to-end tests; ESP32 door LED; camera setup + demo class "
                       "recording; ground-truth checks; slides"),
    ], size=10.5, spacing=5, ico="Users")
    box(s, lx, 6.55, rx + rw - lx, 0.42, fill=TINT, line=None)
    text(s, lx + 0.28, 6.55, rx + rw - lx - 0.5, 0.42, [[("Next step  ", {"bold": True, "color": INDIGO}),
         ("full 75-minute classes in more rooms, with optical-zoom cameras, more students and the real ESP32 "
          "door LED", {})]], size=12, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, "2:35-3:15; the second partner presents this slide. 100%: 8 of 8 students right on each of the last three "
             "runs of our recorded class; the chart shows how we got there from 5 of 8 as we fixed bugs. Working now: every "
             "student found with 0 wrong names, exits confirmed by face, photos rejected, 0.99 s to present, no events "
             "lost. What the AI got wrong: our small Qwen agent made wrong suggestions, so it only recommends. Then "
             "who did what and the next step.")


def main() -> None:
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for build in (s_intro, s_how, s_demo, s_results):
        build(prs)
    prs.core_properties.title = "AttendIQ — final presentation"
    prs.save(str(OUT))
    print("wrote", OUT, round(OUT.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
