"""Builds the AttendIQ final presentation (4 slides, our own style; the course template is only the reference for
what to cover). Run: python presentation/build_own.py [output name]

Inputs (see presentation/README.md): build/architecture.png, build/shots/liveview.png,
build/own/{logo,qr_portal,report_top,admin_crop}.png, documentary/AttendIQ_documentary_90s.mp4.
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
VIDEO = HERE.parent / "documentary" / "AttendIQ_documentary_90s.mp4"
OUT = HERE / (sys.argv[1] if len(sys.argv) > 1 else "AttendIQ_final_presentation.pptx")

REPO = "https://github.com/mdmahi1212/ATTENDIQ"
PORTAL = "https://attendiq-rho.vercel.app"
FONT = "Segoe UI"
TOTAL = 4
DEMO_AT = "1:02"  # where the live demo class starts in the video (shown on slide 3)
TIMELINE = (("0:00", "the problem, the idea"), ("0:11", "architecture, door, room"),
            ("0:28", "verify, exits, anti-cheating"), (DEMO_AT, "live demo class"), ("1:23", "the result"))


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


NAVY, NAVY2, INDIGO, CYAN = rgb("12142B"), rgb("1E2148"), rgb("4F46E5"), rgb("5EE0F0")
BG, CARD, LINE, INK, MUTED = rgb("F4F5FA"), rgb("FFFFFF"), rgb("E1E3EE"), rgb("1F2333"), rgb("5F6478")
TINT, SOFT = rgb("ECEBFE"), rgb("B9BCE6")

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


def dot(slide, x, y, label: str, d=0.4, fill=INDIGO, size=13) -> None:
    c = box(slide, x, y, d, d, fill=fill, line=None, shape=MSO_SHAPE.OVAL)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name, r.font.size, r.font.bold, r.font.color.rgb = FONT, Pt(size), True, CARD


def picture(slide, path: Path, x, y, w=None, h=None, border=True, name=""):
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    if border:
        pic.line.color.rgb = LINE
        pic.line.width = Pt(0.75)
    if name:
        pic.name = name
    return pic


def aspect(path: Path) -> float:
    im = cv2.imread(str(path))
    return im.shape[1] / im.shape[0]


def chrome(slide, n: int, section: str, title: str) -> None:
    """Content slide frame: logo, section label, title, footer with the repo and the slide number."""
    background(slide, BG)
    picture(slide, OWN / "logo.png", 0.6, 0.36, 0.38, 0.38, border=False)
    text(slide, 1.06, 0.39, 3, 0.35, [[("AttendIQ", {"bold": True, "size": 14})]])
    text(slide, 6.73, 0.43, 6.0, 0.3, f"{n:02d} · {section}", size=11, color=INDIGO, bold=True, align=PP_ALIGN.RIGHT)
    text(slide, 0.6, 0.82, 12.1, 0.6, title, size=28, bold=True, name="Title")
    text(slide, 0.6, 7.08, 8, 0.25, [[("Source code: ", {}), (REPO.removeprefix("https://"), {"link": REPO})]],
         size=10, color=MUTED)
    text(slide, 10.73, 7.08, 2, 0.25, f"{n} / {TOTAL}", size=10, color=MUTED, align=PP_ALIGN.RIGHT)


def card(slide, x, y, w, h, heading: str, body, size=12, fill=CARD, spacing=5):
    box(slide, x, y, w, h, fill=fill)
    text(slide, x + 0.28, y + 0.22, w - 0.56, 0.35, heading, size=15, bold=True)
    text(slide, x + 0.28, y + 0.66, w - 0.56, h - 0.8, body, size=size, spacing=spacing)


def notes(slide, t: str) -> None:
    slide.notes_slide.notes_text_frame.text = t


def b(label: str, rest: str, **o) -> list:
    """A paragraph with a bold label."""
    return [(label, {**o, "bold": True}), (rest, o)]


# ----------------------------------------------------------------- slide 1: introduction
def s_intro(prs) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    background(s, NAVY)
    picture(s, OWN / "logo.png", 0.7, 0.6, 0.85, 0.85, border=False)
    text(s, 1.75, 0.5, 6, 0.8, "AttendIQ", size=42, bold=True, color=CARD)
    text(s, 1.78, 1.22, 6.5, 0.4, "Smart classroom attendance with IoT and edge AI", size=16, color=SOFT)
    text(s, 7.6, 0.66, 5.03, 0.3, "Internet of Things · Final project · Week 15", size=12, color=SOFT,
         align=PP_ALIGN.RIGHT)
    text(s, 0.7, 2.0, 6.9, 1.3, "AttendIQ takes attendance by itself. A door camera and a room camera, with AI on a "
                               "classroom laptop, check who is really in the room. Professors, students and admins "
                               "see the result live in our web portals.", size=17, color=CARD)
    flow = (("Cameras", "door + room"), ("Edge AI", "faces, people"), ("Cloud", "rules, records"),
            ("Portals", "live results"))
    fx, fw, gap = 0.7, 1.55, 0.23
    for i, (head, sub) in enumerate(flow):
        x = fx + i * (fw + gap)
        box(s, x, 3.45, fw, 0.72, fill=NAVY2, line=None, radius=0.12)
        text(s, x, 3.53, fw, 0.3, head, size=13, bold=True, color=CARD, align=PP_ALIGN.CENTER)
        text(s, x, 3.83, fw, 0.3, sub, size=10.5, color=SOFT, align=PP_ALIGN.CENTER)
        if i < len(flow) - 1:
            text(s, x + fw, 3.6, gap, 0.4, "›", size=18, bold=True, color=CYAN, align=PP_ALIGN.CENTER)
    lw = 4.75
    lh = lw / aspect(B / "shots" / "liveview.png")
    picture(s, B / "shots" / "liveview.png", 7.88, 2.05, lw, lh, border=False, name="Live AI view")
    text(s, 7.88, 2.05 + lh + 0.08, lw, 0.3, "Our live AI view: door camera (left), room camera (right)", size=10.5,
         color=SOFT)
    cw, cy, ch = 3.83, 4.5, 1.85
    cards = (
        ("TEAM", [b("Team name: ", "AttendIQ"), b("Type: ", "Pair"),
                  [(f"{TUSHAR[0]} · {TUSHAR[1]}", {})],
                  [(f"{FAHIM[0]} · ", {}), (FAHIM[1], {"color": rgb("F5B44A")})]]),
        ("PROBLEM", [b("User: ", "university professors, and their students"),
                     b("Problem: ", "roll call wastes class time, and check-in apps trust a phone: a friend "
                                    "can carry it into class for you")]),
        ("WHY IT MATTERS", [[("Calling roll can take 2–15 minutes of every class", {"bold": True})],
                            [("APS Observer, “On Taking Attendance”", {"color": SOFT, "size": 10.5})],
                            [("Attendance counts toward grades, so it must be fair and hard to fake.", {})]]),
    )
    for i, (head, body) in enumerate(cards):
        x = 0.7 + i * (cw + 0.25)
        box(s, x, cy, cw, ch, fill=NAVY2, line=None)
        text(s, x + 0.25, cy + 0.18, cw - 0.5, 0.3, [[(head, {"bold": True, "color": CYAN, "size": 11})]])
        text(s, x + 0.25, cy + 0.52, cw - 0.5, ch - 0.6, body, size=12, color=CARD, spacing=3)
    text(s, 0.7, 6.7, 5.0, 0.3, [[("GitHub  ", {"bold": True, "color": CYAN}),
                                  (REPO.removeprefix("https://"), {"link": REPO, "color": CARD})]], size=12)
    text(s, 5.9, 6.7, 4.0, 0.3, [[("Portal  ", {"bold": True, "color": CYAN}),
                                  (PORTAL.removeprefix("https://"), {"link": PORTAL, "color": CARD})]], size=12)
    box(s, 11.78, 6.48, 0.85, 0.85, fill=CARD, line=None, radius=0.08)
    picture(s, OWN / "qr_portal.png", 11.83, 6.53, 0.75, 0.75, border=False, name="Portal QR code")
    text(s, 10.0, 6.73, 1.65, 0.3, "scan for the portal", size=10, color=SOFT, align=PP_ALIGN.RIGHT)
    notes(s, "About 40 s. Say the team and both names first. The user is a professor: roll call costs 2 to 15 "
             "minutes a class, and check-in apps trust a phone, so a friend can check you in. AttendIQ uses a door "
             "camera, a room camera and AI on a classroom laptop to see who is really in the room, and shows it live "
             "in the portals. The picture is our real live AI view.")


# ----------------------------------------------------------------- slide 2: how it works
STEPS = (
    ("Sense", "Door camera (inside, aimed at the door) and room camera (front, facing the seats). Phones stream "
              "as IP cameras in our tests; an ESP32 LED sits at the door."),
    ("Edge AI", "Classroom laptop (RTX 3060): two face models must agree, plus an anti-spoof check. YOLO11x "
                "counts people; body tracking sees who leaves."),
    ("Connect", "Only small JSON events travel over MQTT (QoS 1), never video. If the Wi-Fi drops, a local outbox "
                "keeps them and sends them later."),
    ("Decide", "Supabase Postgres stores every event. A SQL rule engine runs every minute: present, late, absent, "
               "left early. Count mismatch → students are asked to verify."),
    ("Act", "Door LED turns green or red. Web Push “verify now”: face + liveness + seat tap or room QR. Live "
            "dashboard, reports, appeals, audit log."),
    ("AI review", "After class, a local Qwen model reads the event log and suggests corrections and a summary. "
                  "People decide."),
)
LAYERS = (("L1", "Devices", "cameras, LED"), ("L2", "Connect", "Wi-Fi, MQTT"), ("L3", "Edge", "laptop AI"),
          ("L4", "Store", "Postgres"), ("L5", "Abstract", "rules, views"), ("L6", "Apps", "3 portals"),
          ("L7", "People", "review, appeal"))


def s_how(prs) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    chrome(s, 2, "SYSTEM", "How AttendIQ works")
    aw = 7.35
    ah = aw / aspect(B / "architecture.png")
    picture(s, B / "architecture.png", 0.6, 1.5, aw, ah, name="Architecture diagram")
    ly = 1.5 + ah + 0.2
    lw = (aw - 6 * 0.1) / 7
    for i, (code, name, sub) in enumerate(LAYERS):
        x = 0.6 + i * (lw + 0.1)
        box(s, x, ly, lw, 1.0, fill=TINT, line=None, radius=0.1)
        text(s, x, ly + 0.08, lw, 0.25, code, size=10.5, bold=True, color=INDIGO, align=PP_ALIGN.CENTER)
        text(s, x, ly + 0.33, lw, 0.28, name, size=12, bold=True, align=PP_ALIGN.CENTER)
        text(s, x, ly + 0.62, lw, 0.28, sub, size=10, color=MUTED, align=PP_ALIGN.CENTER)
    text(s, 0.6, ly + 1.1, aw, 0.3, "Cisco 7-layer IoT model · no single signal decides: door, room camera and phone "
                                    "proof are combined", size=10.5, color=MUTED)
    sx, sw = 8.2, 4.53
    rh, gap = 0.85, 0.07
    for i, (head, detail) in enumerate(STEPS):
        y = 1.5 + i * (rh + gap)
        box(s, sx, y, sw, rh)
        dot(s, sx + 0.14, y + 0.2, str(i + 1), d=0.4)
        text(s, sx + 0.66, y + 0.1, sw - 0.8, rh - 0.15,
             [[(head + "  ", {"bold": True, "size": 12.5, "color": INDIGO}), (detail, {})]], size=10.5)
    notes(s, "About 50 s. Left: our architecture on the Cisco 7 layers, from the cameras up to the people who review. "
             "Right: point at the six steps top to bottom. Sense with two cameras, run the AI on the classroom laptop, "
             "send only small events over MQTT, decide with SQL rules in the cloud, act with the door LED, push and "
             "the dashboard, and after class a local AI suggests corrections that people approve.")


# ----------------------------------------------------------------- slide 3: demo + key facts
def s_demo(prs) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    chrome(s, 3, "DEMO", "Live demo and key facts")
    vx, vy, vw = 0.6, 1.5, 7.35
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
                                         (f"click to play full screen · Esc returns · live demo class from {DEMO_AT}",
                                          {"color": MUTED})]], size=11.5)
    # what the video shows, and when (scene starts of the 1:30 cut)
    ty, gap = vy + vh + 0.5, 0.12
    tw = (vw - 4 * gap) / 5
    for i, (at, what) in enumerate(TIMELINE):
        x = vx + i * (tw + gap)
        live = at == DEMO_AT
        box(s, x, ty, tw, 0.82, fill=INDIGO if live else TINT, line=None, radius=0.1)
        text(s, x + 0.12, ty + 0.08, tw - 0.24, 0.25, at, size=11, bold=True, color=CARD if live else INDIGO)
        text(s, x + 0.12, ty + 0.34, tw - 0.24, 0.45, what, size=10, color=CARD if live else INK)
    card(s, 8.2, 1.5, 4.53, 5.45, "Key facts", [
        b("Data: ", "our own enrolled faces (8 students, 512-d vectors in pgvector) and a recorded 7-min "
                    "two-camera class; a 30-student simulator for load tests"),
        b("Models: ", "InsightFace (SCRFD, ArcFace, glintr100), liveness ONNX, YOLO11x + BoT-SORT, "
                      "MediaPipe in the browser"),
        b("AI agent in the system: ", "Qwen 2.5 3B on Ollama, on the laptop GPU. After class it gives the "
                                      "professor and admin a summary and suggested corrections"),
        b("Agent tools: ", "read-only: event log in, suggestions out. It cannot change attendance"),
        b("Human decides: ", "every attendance change, needs-review cases and appeals; all logged"),
        b("Built with: ", "Claude Code as our coding assistant for writing code, tests and debugging; we "
                          "reviewed and tested every change"),
    ], size=11.5, spacing=6)
    notes(s, f"About 50 s, the video plays full screen. It shows the idea, then from {DEMO_AT} our live demo class: "
             "the live AI view, the professor dashboard and the final result. Key facts: our own data, the models, the "
             "local Qwen agent that only suggests, and Claude Code, which helped us build it.")


# ----------------------------------------------------------------- slide 4: results and lessons
RUNS = (5, 5, 7, 8, 7, 8, 8, 7, 8, 8, 8)  # docs/ATTENDANCE_EVALUATION.md, runs in order (Dec 4-7)


def s_results(prs) -> None:
    s = prs.slides.add_slide(prs.slide_layouts[6])
    chrome(s, 4, "RESULTS", "Results and lessons")
    lx, lw, rx, rw = 0.6, 5.7, 6.55, 6.18
    box(s, lx, 1.5, lw, 2.75, fill=INDIGO, line=None)
    text(s, lx + 0.3, 1.66, 2.2, 0.3, [[("RESULT", {"bold": True, "color": rgb("D9D6FF"), "size": 11})]])
    text(s, lx + 0.3, 1.88, 2.4, 0.9, "8 / 8", size=46, bold=True, color=CARD)
    text(s, lx + 0.3, 2.78, 2.1, 1.3, "students judged correctly in our recorded 7-min class, on each of the last 3 runs",
         size=11.5, color=rgb("E4E2FF"))
    cd = CategoryChartData()
    cd.categories = [str(i + 1) for i in range(len(RUNS))]
    cd.add_series("Correct (of 8)", RUNS)
    gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(lx + 2.55), Inches(1.68), Inches(3.0),
                            Inches(2.45), cd)
    ch = gf.chart
    ch.has_legend = False
    ch.has_title = True
    ch.chart_title.text_frame.text = "correct per test run, as we fixed bugs"
    tr = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    tr.size, tr.color.rgb, tr.name, tr.bold = Pt(10), rgb("E4E2FF"), FONT, False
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
    card(s, lx, 4.42, lw, 2.0, "Limitation", [
        [("Tested on one 7-minute class with 8 students in one room. It needs longer classes, more rooms and "
          "more students before we can trust the number.", {})],
        [("A real room needs optical-zoom cameras and a GPU laptop: an expensive setup for a whole university.",
          {})],
    ], size=11.5, spacing=6)
    card(s, rx, 1.5, rw, 2.75, "What went wrong, and how we fixed it", [
        b("Swapped body tracks: ", "when two students crossed, an exit was blamed on the wrong one (Fahad marked "
                                   "absent when Nahid left). Fixed: an exit counts only when the face confirms the "
                                   "body; unclear exits go to review. Now 8/8."),
        b("Hidden faces: ", "caps and turned heads beat the door camera. Fixed: the room camera checks every 5 s "
                            "and marks the students the door missed."),
        b("Qwen, a small local model: ", "it sometimes gave wrong or broken suggestions, so it only summarises and "
                                         "recommends. It has no admin power."),
    ], size=10.5, spacing=4)
    card(s, rx, 4.42, rw, 2.0, "Who did what", [
        b("Tushar: ", "7-layer architecture, edge AI (faces, count, exits), MQTT + offline outbox, face API, "
                      "Supabase schema + SQL rules, local AI review, documentary video"),
        b("Fahimur: ", "Next.js portals, PWA + Web Push, auth + appeals, liveness + face enrollment, room QR + "
                       "GPS, ESP32 LED + cameras, live testing, slides"),
    ], size=10.5, spacing=5)
    box(s, lx, 6.55, rx + rw - lx, 0.42, fill=TINT, line=None)
    text(s, lx + 0.28, 6.55, rx + rw - lx - 0.5, 0.42, [[("Next step  ", {"bold": True, "color": INDIGO}),
         ("full 75-minute classes in more rooms, with optical-zoom cameras, more students and the real ESP32 "
          "door LED", {})]], size=12, anchor=MSO_ANCHOR.MIDDLE)
    notes(s, "About 40 s; the second partner presents this slide. 8 of 8 students right on each of the last three runs of our "
             "recorded class; the chart shows how we got there from 5 of 8. Be honest about the limit: one short class "
             "with 8 students, and the cameras cost money. Then what went wrong and how we fixed it, who did what, "
             "and the next step.")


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
