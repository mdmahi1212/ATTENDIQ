# Final presentation

4 slides in our own style (`build_own.py`; the course template is only the reference for what to cover):
team + problem, how it works (template pipeline with icons, architecture, Cisco 7 layers), demo video + key facts,
results and lessons.

Build: `python presentation/build_own.py AttendIQ_final_presentation_v10.pptx` (embeds `documentary/AttendIQ_documentary_90s.mp4`;
rebuild the video first if it changed). Inputs: `build/architecture.png` (from `architecture.html`), `build/shots/liveview.png`,
`build/own/{logo,qr_portal}.png`, `build/own/icons/*.png` (lucide icons rendered with apps/web's lucide-react + sharp). Still to fill: Fahimur Rahman's student ID.

Older template-based builder: `build_deck.py`.

---

# Final presentation (course template, 5 slides)

`AttendIQ_final_presentation.pptx` (not in git: 77 MB with the 1:30 documentary embedded).

1. Team and problem · 2. Architecture (Cisco 7 layers, `architecture.html`) · 3. How it works + demo video
(plays full screen on click) · 4. Results and lessons (who did what: `MEMBERS` in `build_deck.py`) · 5. Screenshots: last demo report, live AI view, admin portal.

Rebuild:
1. `build/tpl.pptx` = the course template; with the pptx skill's `add_slide.py` duplicate slide 2 after slide 1 and
   slide 3 at the end (-> `build/s2.pptx`).
2. `build/architecture.png` = full-page screenshot of `architecture.html` at 1600 px wide, scale 2 (Playwright).
3. `build/shots/`: `report-65bf7922.png` (`/admin/demo/<id>`), `admin.png` (`/admin`), 1600x900 as the e2e admin;
   `liveview.png` = the edge live view page (`apps/edge/edge/liveview.py` PAGE) with frames from
   `documentary/assets/live_*.mp4`.
4. `python presentation/build_deck.py` (needs python-pptx, opencv; renders the 1:30 documentary in first).

Still to fill in by the team (orange brackets): team name, Fahimur Rahman's student ID, date.
