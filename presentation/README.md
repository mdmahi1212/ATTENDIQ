# Final presentation (course template, 5 slides)

`AttendIQ_final_presentation.pptx` (not in git: 77 MB with the 1:30 documentary embedded).

1. Team and problem · 2. Architecture (Cisco 7 layers, `architecture.html`) · 3. How it works + demo video
(plays full screen on click) · 4. Results and lessons · 5. Contribution table (2 members, `MEMBERS` / `CONTRIB` in
`build_deck.py`; the split is a draft for the team to correct) · 6. Screenshots: last demo report, live AI view, admin portal.

Rebuild:
1. `build/tpl.pptx` = the course template; with the pptx skill's `add_slide.py` duplicate slide 2 after slide 1 and
   slide 3 at the end (-> `build/s2.pptx`), then one more slide (-> `build/s3.pptx`; the builder moves it to slide 5).
2. `build/architecture.png` = full-page screenshot of `architecture.html` at 1600 px wide, scale 2 (Playwright).
3. `build/shots/`: `report-65bf7922.png` (`/admin/demo/<id>`), `admin.png` (`/admin`), 1600x900 as the e2e admin;
   `liveview.png` = the edge live view page (`apps/edge/edge/liveview.py` PAGE) with frames from
   `documentary/assets/live_*.mp4`.
4. `python presentation/build_deck.py` (needs python-pptx, opencv; renders the 1:30 documentary in first).

Still to fill in by the team (orange brackets): team name, Fahimur Rahman's student ID, date.
