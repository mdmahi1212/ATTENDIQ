"""Builds presentation/AttendIQ_final_presentation.pptx from the course template (user request 2026-12-12).

Inputs (made beforehand, see presentation/README.md): build/s2.pptx (template with slides 2 and 3 duplicated),
build/architecture.png, build/shots/*.png, documentary/AttendIQ_documentary_90s.mp4.
Run: python presentation/build_deck.py
"""

from __future__ import annotations

import copy
from pathlib import Path

import cv2
from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

HERE = Path(__file__).parent
B = HERE / "build"
VIDEO = HERE.parent / "documentary" / "AttendIQ_documentary_90s.mp4"
OUT = HERE / "AttendIQ_final_presentation.pptx"
DARK, BODY, LABEL, MUTED = RGBColor(0x1F, 0x2A, 0x37), RGBColor(0x3A, 0x46, 0x51), RGBColor(0x1F, 0x4E, 0x5A), \
    RGBColor(0x5B, 0x66, 0x70)
TITLE = "AttendIQ"
# (name, student id, short part) - the student id in [brackets] is still to be filled in by the team
MEMBERS = (("Mohammad Mahi Imran Tushar", "24013610", "edge AI, IoT messaging, cloud backend"),
           ("Fahimur Rahman", "[Student ID]", "web portals, testing + demo class, video + slides"))
# Contribution table (draft split, user request 2026-12-12: the team corrects it): area, what, Mahi %, Fahim %
CONTRIB = (
    ("Idea + Cisco 7-layer design", "problem, requirements, architecture, attendance rules", 50, 50),
    ("Sensing + edge AI", "phone cameras, face recognition, YOLO11x counting, body tracking, anti-spoof", 70, 30),
    ("IoT messaging", "MQTT (Mosquitto), ingest worker, offline outbox, device keys", 70, 30),
    ("Cloud backend", "Supabase schema + RLS, SQL rule engine, face API, web push", 60, 40),
    ("Web portals", "admin, professor and student PWA, live dashboard, reports, appeals", 40, 60),
    ("Local AI review", "Ollama / opencode review of each class, recommend-only", 60, 40),
    ("Testing + demo", "unit / e2e tests, recorded demo class, evaluation (8/8)", 40, 60),
    ("Presentation", "milestone reports, documentary video, slides", 40, 60),
)
DONOR = None
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main"}


def shape(slide, name: str):
    return next(s for s in slide.shapes if s.name == name)


def drop(slide, *names: str) -> None:
    for n in names:
        el = shape(slide, n)._element
        el.getparent().remove(el)


def fill(slide, name: str, value: str, para: int = 0, color: RGBColor = BODY) -> None:
    """Replace the orange [bracket] run of a paragraph with real text, in the template's dark body colour."""
    p = shape(slide, name).text_frame.paragraphs[para]
    run = next(r for r in reversed(p.runs) if "[" in r.text)
    run.text = value
    run.font.color.rgb = color


def set_text(slide, name: str, value: str, color: RGBColor | None = None) -> None:
    """Set a one-run paragraph's text, keeping its font."""
    p = shape(slide, name).text_frame.paragraphs[0]
    p.runs[0].text = value
    for r in p.runs[1:]:
        r._r.getparent().remove(r._r)
    if color is not None:
        p.runs[0].font.color.rgb = color


def grow(slide, name: str, height: float) -> None:
    sh = shape(slide, name)
    sh.height = Inches(height)
    sh.text_frame.word_wrap = True


def footer(slide, name: str) -> None:
    fill(slide, name, TITLE, color=MUTED)  # the last bracket is [Project title]; [Team name] stays for the team


def header(slide, n: int, label: str, times: str) -> None:
    set_text(slide, "Text 3", f"SLIDE {n} OF 6 · {label}")
    shape(slide, "Text 3").width = Inches(9)
    set_text(slide, "Text 4", times)


def notes(slide, text: str) -> None:
    ns = slide.notes_slide
    if ns.notes_text_frame is None:  # a copied slide gets a bare notes page: borrow the template's notes box
        donor = next(sh for sh in DONOR.notes_slide.shapes if sh.is_placeholder and sh.placeholder_format.idx == 1)
        ns.shapes._spTree.append(copy.deepcopy(donor._element))
    ns.notes_text_frame.text = text


def picture(slide, path: Path, x: float, y: float, w: float | None = None, h: float | None = None, border: bool = True):
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    if border:
        pic.line.color.rgb = RGBColor(0xD9, 0xD3, 0xC7)
        pic.line.width = Pt(0.75)
    return pic


def caption(slide, x: float, y: float, w: float, bold: str, rest: str) -> None:
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(0.3))
    tf = tb.text_frame
    tf.margin_left = tf.margin_right = 0
    p = tf.paragraphs[0]
    for text, b in ((bold, True), (rest, False)):
        r = p.add_run()
        r.text = text
        r.font.size, r.font.bold, r.font.name = Pt(11), b, "Times New Roman"
        r.font.color.rgb = LABEL if b else BODY


def crop(src: Path, dst: Path, x0: int, y0: int, x1: int, y1: int) -> Path:
    im = cv2.imread(str(src))
    cv2.imwrite(str(dst), im[y0:y1, x0:x1])
    return dst


def slide_team(s) -> None:
    header(s, 1, "TEAM AND PROBLEM", "0:00 – 0:30")
    set_text(s, "Text 5", "AttendIQ — attendance that asks for proof", DARK)
    set_text(s, "Text 6", "Two classroom cameras and edge AI mark who is really in the room, for professors and "
                          "university students.", BODY)
    fill(s, "Text 10", "Pair")
    fill(s, "Text 11", f"{MEMBERS[0][0]} · {MEMBERS[0][1]}")
    p2 = shape(s, "Text 11").text_frame.paragraphs[1]
    p2.runs[0].text = f"{MEMBERS[1][0]} · "
    p2.runs[0].font.color.rgb = BODY
    r = p2.add_run()
    r.text = MEMBERS[1][1]
    r.font.size, r.font.name, r.font.color.rgb = Pt(12), "Times New Roman", RGBColor(0xB8, 0x54, 0x20)
    fill(s, "Text 14", "university professors taking attendance, and their students")
    fill(s, "Text 15", "roll call wastes time; check-in apps can be faked")
    grow(s, "Text 16", 0.75)
    fill(s, "Text 16", "Bluetooth / GPS check-in apps prove where a phone is, not who is in the room: a friend can "
                       "carry it in.")
    notes(s, "30 s. Say the team and names in 5 seconds. Then: professors lose class time to roll call, and the "
             "check-in apps that replace it trust a phone, so a friend can check you in. AttendIQ marks a student "
             "only when the cameras see that person in the room.")


def slide_architecture(s) -> None:
    header(s, 2, "SYSTEM ARCHITECTURE", "0:30 – 1:00")
    set_text(s, "Text 5", "Our Cisco 7-layer IoT architecture")
    keep = {"Shape 0", "Image 0", "Text 1", "Text 2", "Text 3", "Text 4", "Text 5"}
    for sh in list(s.shapes):
        if sh.name not in keep:
            sh._element.getparent().remove(sh._element)
    im = cv2.imread(str(B / "architecture.png"))
    h = 5.38
    w = h * im.shape[1] / im.shape[0]
    pic = picture(s, B / "architecture.png", (13.333 - w) / 2, 1.98, w, h)
    pic.name = "Architecture diagram"
    notes(s, "30 s. Left to right: sensing (door camera aimed at the door, room camera at the front), the edge laptop "
             "runs the AI on its GPU and sends only small events over MQTT (never video), the cloud stores events "
             "and runs the rule engine, the apps show the result. Bottom: no single signal decides; door, room "
             "camera and phone verification are combined. NEW badges = changed since Milestone 2.")


def slide_demo(s) -> None:
    header(s, 3, "SYSTEM AND DEMO", "1:00 – 2:50")
    for name, value in (("Text 8", "door + room cameras"), ("Text 11", "campus/B204/gate/event"),
                        ("Text 14", "InsightFace + YOLO11x"), ("Text 17", "Qwen 2.5 3B review"),
                        ("Text 20", "mark · LED · alert")):
        fill(s, name, value)
    facts = (("Text 23", "our enrolled faces + a recorded 7-min class (8 students)"),
             ("Text 24", "local Qwen 2.5 3B (Ollama, laptop GPU); opencode optional"),
             ("Text 25", "none, read-only: event log in, JSON proposals out"),
             ("Text 26", "every attendance change: the AI only recommends"))
    for name, value in facts:
        fill(s, name, value)
    sh = shape(s, "Text 26")
    extra = copy.deepcopy(sh._element)
    sh._element.addnext(extra)
    new = next(x for x in s.shapes if x._element is extra)
    new.top = sh.top + Inches(0.32)
    new.name = "Text 26b"
    p = new.text_frame.paragraphs[0]
    p.runs[0].text = "Every change is logged:"
    p.runs[2].text = "audit log by DB trigger; students can appeal"
    p.runs[2].font.color.rgb = BODY
    # the dashed "insert your video" box -> the 1:30 documentary, playing full screen
    box = shape(s, "Shape 27")
    x, y, w = box.left, box.top, box.width
    drop(s, "Shape 27", "Image 10", "Text 28", "Text 29")
    vh = int(w * 9 / 16)
    poster = B / "poster.jpg"
    cap = cv2.VideoCapture(str(VIDEO))
    cap.set(cv2.CAP_PROP_POS_MSEC, 89_000)  # final frame: 8/8 correct + AttendIQ
    cv2.imwrite(str(poster), cap.read()[1])
    movie = s.shapes.add_movie(str(VIDEO), x, y, w, vh, poster_frame_image=str(poster), mime_type="video/mp4")
    movie.name = "Demo video (1:30)"
    for v in s._element.iter("{%s}video" % NS["p"]):
        v.set("fullScrn", "1")  # Video Tools > Playback > Play Full Screen
    caption(s, Emu_in(x), Emu_in(y + vh) + 0.08, Emu_in(w), "Demo video, 1:30. ",
            "Click to play: it opens full screen. Esc returns to the slide.")
    footer(s, "Text 30")
    notes(s, "1 min 50 s. 20 s on the pipeline, left to right: two phone cameras, events over MQTT topic "
             "campus/B204/gate/event, InsightFace + YOLO11x on the laptop GPU, rule engine decides, a local Qwen "
             "model reviews the class afterwards and only recommends. Then click the video: it plays full screen "
             "(1:30). Press Esc if you need to stop it early.")


def Emu_in(v: int) -> float:  # noqa: N802
    return v / 914400


def slide_results(s) -> None:
    header(s, 4, "RESULTS", "2:50 – 3:30")
    set_text(s, "Text 8", "8 / 8", DARK)
    fill(s, "Text 9", "students judged correctly in our recorded 7-min demo class, on 4 runs")
    grow(s, "Text 12", 1.0)
    fill(s, "Text 12", "Phone cameras: back-row faces are small, and caps or turned heads hide them. When two students' "
                       "body tracks swap, an exit can't be named, so the rules mark needs_review instead of guessing.")
    grow(s, "Text 15", 1.0)
    fill(s, "Text 15", "Our local AI reviewer (Qwen 3.5 9B) proposed 3 changes, e.g. jidan → present, Refat → absent. "
                       "We checked each against the video: all wrong. So the AI only recommends; people decide.")
    for name, (who, _, part) in zip(("Text 18", "Text 19"), MEMBERS):
        set_text(s, name, "", BODY)
        p = shape(s, name).text_frame.paragraphs[0]
        p.runs[0].text = f"{who}: "
        p.runs[0].font.bold = True
        r = p.add_run()
        r.text = part
        r.font.size, r.font.name, r.font.color.rgb = Pt(12), "Times New Roman", BODY
    drop(s, "Text 20")
    fill(s, "Text 21", "a full 75-minute class with optical-zoom cameras and the real ESP32 door LED", color=DARK)
    footer(s, "Text 22")
    notes(s, "40 s. One number: 8 of 8 students judged correctly on our recorded demo class, on 4 runs. One "
             "limitation: small or hidden faces and swapped body tracks, handled by needs_review. One AI mistake: the "
             "local LLM's proposals were wrong against the video, which is why it can only recommend.")


def slide_contrib(s) -> None:
    header(s, 5, "CONTRIBUTION", "3:30 – 4:00")
    set_text(s, "Text 5", "Who did what")
    keep = {"Shape 0", "Image 0", "Text 1", "Text 2", "Text 3", "Text 4", "Text 5"}
    for sh in list(s.shapes):
        if sh.name not in keep:
            sh._element.getparent().remove(sh._element)
    rows, cols = len(CONTRIB) + 2, 4
    widths = (2.75, 5.6, 1.6, 1.6)
    tbl_shape = s.shapes.add_table(rows, cols, Inches(0.889), Inches(2.0), Inches(sum(widths)), Inches(0.4 * rows))
    tbl_shape.name = "Contribution table"
    t = tbl_shape.table
    for i, w in enumerate(widths):
        t.columns[i].width = Inches(w)
    head = ("Part of the project", "What it covers", MEMBERS[0][0].split()[-1], MEMBERS[1][0].split()[0])
    body = [(a, w, f"{m} %", f"{f} %") for a, w, m, f in CONTRIB]
    total_m = round(sum(c[2] for c in CONTRIB) / len(CONTRIB))
    body.append(("Overall", "average of the parts above", f"{total_m} %", f"{100 - total_m} %"))
    for r, values in enumerate((head, *body)):
        t.rows[r].height = Inches(0.4)
        for c, v in enumerate(values):
            cell = t.cell(r, c)
            cell.fill.solid()
            last = r == rows - 1
            cell.fill.fore_color.rgb = RGBColor(0x12, 0x27, 0x3D) if r == 0 else (
                RGBColor(0xEA, 0xF0, 0xEF) if last else (RGBColor(0xFD, 0xFB, 0xF6) if r % 2 else RGBColor(0xF4, 0xF0, 0xE8)))
            cell.margin_left = cell.margin_right = Inches(0.12)
            cell.vertical_anchor = 3  # middle
            p = cell.text_frame.paragraphs[0]
            p.alignment = 2 if c >= 2 else 1  # centre the percentages
            run = p.add_run()
            run.text = v
            run.font.name, run.font.size = "Times New Roman", Pt(13 if r == 0 else 12)
            run.font.bold = r == 0 or c == 0 or last
            run.font.color.rgb = RGBColor(0xF7, 0xF4, 0xEE) if r == 0 else (LABEL if c == 0 else BODY)
    tbl = tbl_shape._element.graphic.graphicData.tbl
    tbl.tblPr.set("bandRow", "0")
    tbl.tblPr.set("firstRow", "0")
    note = s.shapes.add_textbox(Inches(0.889), Inches(2.0 + 0.4 * rows + 0.15), Inches(sum(widths)), Inches(0.3))
    note.text_frame.margin_left = 0
    r = note.text_frame.paragraphs[0].add_run()
    r.text = (f"{MEMBERS[0][0]} · {MEMBERS[0][1]}    |    {MEMBERS[1][0]} · {MEMBERS[1][1]}")
    r.font.name, r.font.size, r.font.color.rgb = "Times New Roman", Pt(11), MUTED
    notes(s, "30 s. Each says in one sentence what they built: the edge AI and backend, and the web portals, "
             "testing and the demo. Percentages are our own estimate of the share of work.")


def slide_screens(s) -> None:
    header(s, 6, "DEMO SCREENSHOTS", "4:00 – 4:30")
    set_text(s, "Text 5", "The system at work")
    keep = {"Shape 0", "Image 0", "Text 1", "Text 2", "Text 3", "Text 4", "Text 5"}
    for sh in list(s.shapes):
        if sh.name not in keep:
            sh._element.getparent().remove(sh._element)
    sh_dir = B / "shots"
    report = crop(sh_dir / "report-65bf7922.png", B / "report_crop.png", 300, 80, 1560, 935)
    dash = crop(sh_dir / "admin.png", B / "admin_crop.png", 0, 0, 1600, 900)
    top, cap_h, right_w, gap = 1.98, 0.32, 4.55, 0.3
    lv = cv2.imread(str(sh_dir / "liveview.png"))
    lv_h = right_w * lv.shape[0] / lv.shape[1]
    dash_h = right_w * 9 / 16
    total = lv_h + cap_h + 0.12 + dash_h + cap_h
    rep = cv2.imread(str(report))
    left_w = 12.444 - 0.889 - right_w - gap
    rep_h = min(total - cap_h, left_w * rep.shape[0] / rep.shape[1])
    rep_w = rep_h * rep.shape[1] / rep.shape[0]
    x_r = 0.889 + rep_w + gap
    right_w = 12.444 - x_r
    lv_h = right_w * lv.shape[0] / lv.shape[1]
    dash_h = right_w * 9 / 16
    picture(s, report, 0.889, top, rep_w, rep_h).name = "Last demo result"
    caption(s, 0.889, top + rep_h + 0.04, rep_w, "Last demo result · ",
            "class report, Dec 7: 4 present, 2 left and did not return, 2 never came — all correct")
    picture(s, sh_dir / "liveview.png", x_r, top, right_w, lv_h).name = "Live AI view"
    caption(s, x_r, top + lv_h + 0.04, right_w, "Live AI view · ", "door + room camera streams with the AI's boxes")
    y2 = top + lv_h + cap_h + 0.12
    picture(s, dash, x_r, y2, right_w, dash_h).name = "Admin portal"
    caption(s, x_r, y2 + dash_h + 0.04, right_w, "Admin portal · ", "dashboard of the web app (Next.js + Supabase)")
    notes(s, "30 s. Left: the report of our last demo class; every student is right and each line says why (door "
             "camera, room camera, left and did not come back). Top right: the live AI view on the laptop, door and "
             "room streams with recognised faces and counted bodies; nothing is stored. Bottom right: the admin "
             "portal.")


def main() -> None:
    prs = Presentation(str(B / "s3.pptx"))
    ids = prs.slides._sldIdLst
    extra = ids[2]  # the extra copy -> slide 5 (contribution), before the screenshots
    ids.remove(extra)
    ids.insert(4, extra)
    s = list(prs.slides)
    global DONOR
    DONOR = s[0]
    slide_team(s[0])
    slide_architecture(s[1])
    slide_demo(s[2])
    slide_results(s[3])
    slide_contrib(s[4])
    slide_screens(s[5])
    prs.save(str(OUT))
    print("wrote", OUT, round(OUT.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
