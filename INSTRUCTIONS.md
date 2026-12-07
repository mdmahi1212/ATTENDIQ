# INSTRUCTIONS â€” everything you have to do, in one place

Kept up to date after every change. Short steps only. Setting up a brand-new laptop: `README.md` (Quick start).
Accounts and passwords are NOT written here (this repo is public): use the ones you already have.

## AI attendance review
In **Admin → Settings → AI attendance review**, choose Off, Recommend, or Auto-apply and the **AI model**: a local Ollama model (`qwen2.5:3b` is the default: it fits the 6 GB GPU, ~10–15 s per class; the 9B models run mostly on the CPU and take minutes), or an **opencode** model (`opencode/big-pickle` and the other free `opencode/*` models are cloud: the class timeline with student IDs, statuses and times, no names or images, leaves the laptop; `ollama/*` through opencode stays local; "Other opencode model…" takes any id from `opencode models`). The review runs in its own **ai-review** window (`scriptsun-ai-review.ps1`, started by `start-classroom.ps1` and the video demo), so it finishes after class. AI findings are in **Admin → AI review**. Auto-apply is limited to eligible high-confidence corrections (minimum 98%); manual, appealed, excused, left-early, and locked records are protected.

---

> **2026-11-29: more accurate face model (glintr100).** Tanim, Fahad, Sourav, jidan, Jjjj and Nahid already have it (taken from the demo videos, no re-enroll). Only **Mahi and Fahim** need it: do **Face enrollment once more** with the face API running, or appear in a recorded video and run `scriptsackfill-v2-from-footage.py`. Until then they are matched with the old model (still works). The model file is in `apps/face-api/models/models/antelopev2/` (not in git).

## 1. Tomorrow: film the demo videos (5 people, 2 phones, about 9Â½ min)

### Before filming (do this first, about 5 min per new person)
1. Laptop: start the face API so new faces can be enrolled:
   `powershell -ExecutionPolicy Bypass -File scripts\start-face-api.ps1`
2. Each new person, on their own phone: open https://attendiq-rho.vercel.app â†’ **Student sign up** â†’ then
   **Face enrollment** (follow the camera steps) â†’ turn **notifications on** when asked.
   No email is sent (Supabase â†’ Authentication â†’ Email â†’ "Confirm email" is OFF; the free email sender allows only a
   few emails per hour). Forgot a password? Admin â†’ People â†’ one-time password link (no email).
3. Admin (website): **Admin â†’ Enrollments** â†’ add all 5 to **IOT401-01**.
   Check **Admin â†’ Face enrollment**: all 5 show **active**. (Mahi and Fahim are already done.)
4. Decide who is **Person 1â€“5** (table below). Person 4 keeps their phone in their pocket during filming
   and brings it to the presentation.
5. Both filming phones: charged, **at least 2 GB free**, camera set to **1080p, 30 fps** (not 4K, not 60 fps).
   Put each on a stand (or stack of books) so it stays **completely still**; nobody holds them.

### Where the phones go
| Phone | Where | Points at | Hold it |
|---|---|---|---|
| **Phone 1** (door video) | **outside** the door, at head height, 1.5â€“2 m from the door | the faces of people walking **in** | **landscape**, still |
| **Phone 2** (room video) | **inside**, in a **front corner** of the room | the students' faces (back row too) **and** the door | **landscape**, still |

Good light on faces. No window behind the people (backlight hides faces). All 5 seats must be inside phone 2's picture.

### What happens (press record on both phones at the same moment: "3-2-1-record")
| Video time | Who | Does | Result in the system |
|---|---|---|---|
| 0:00 | â€” | both phones recording; nobody in view | class starts |
| 0:20 | **Person 1** | walks in **facing phone 1**, slowly, sits | **present** |
| 0:40 | **Person 2** | walks in facing phone 1, sits | **present** |
| 1:00 | **Person 3** | walks in facing phone 1, sits | **present** |
| 1:20 | **Person 4** | walks in **looking down at their phone** (face hidden from phone 1), sits | not marked: the room camera sees 4 people but only 3 are marked |
| 2:00 | â€” | (nothing to do) | the system sends **"Verify now"** to students not marked yet |
| 4:00 | **Person 5** | walks in facing phone 1, sits | **late** |
| 5:00 | **Person 2** | gets up, walks **out** past phone 2 (face visible to phone 2) | â€” |
| 5:40 | **Person 2** | walks back **in** facing phone 1, sits again | stays **present** |
| 6:00 | **Person 3** | gets up, walks **out** past phone 2, does **not** come back | 7:00: professor gets **"Count does not match"**; end: **absent** |
| 9:30 | â€” | stop both phones | â€” |

Rules: walk one at a time at normal speed, look at phone 1 when walking in (except Person 4), sit still,
nobody else walks through either picture.

### Short version: 5-minute class (same people, same phone places, about 4Â¾ min)
Film this as a **second pair of videos** (e.g. `C:\videos\door5.mp4` and `room5.mp4`). Timing is tight, so walk exactly on time.

| Video time | Who | Does | Result in the system |
|---|---|---|---|
| 0:00 | â€” | both phones recording; nobody in view | class starts |
| 0:10 | **Person 1** | walks in facing phone 1, sits | **present** |
| 0:20 | **Person 2** | walks in, sits | **present** |
| 0:30 | **Person 3** | walks in, sits | **present** |
| 0:40 | **Person 4** | walks in **looking down** (face hidden), sits | not marked |
| 1:00 | â€” | â€” | **"Verify now"** to students not marked (open for 2 min) |
| 1:30 | **Person 5** | walks in facing phone 1, sits | **late** |
| 1:50 | **Person 3** | walks **out** past phone 2, does **not** come back | 3:00: professor gets **"Count does not match"**; end: **absent** |
| 2:20 | **Person 2** | walks **out** past phone 2 | â€” |
| 2:40 | **Person 2** | walks back **in** facing phone 1, sits | stays **present** |
| 4:45 | â€” | stop both phones | â€” |

In the presentation press **5 min** instead of 10 min. Person 4 must finish "Verify now" before minute 3. Same final result as the 10-minute class.

### After filming
1. Copy both videos into the project's **`demo\videos`** folder and name them **`door.mp4`** (phone 1) and
   **`room.mp4`** (phone 2). The 5-minute pair: **`door5.mp4`** + **`room5.mp4`**.
2. Double-click **`demo\SETUP-CAMERAS.bat`**. It sends one picture from each video to the website and opens it.
3. Website: **Operator â†’ Devices â†’ edge-B204 â†’ room camera ("inside")**:
   **Seat area** (click around the seats) â†’ **Exit line** (2 clicks between the seats and the door) â†’
   **Door side** (1 click on the door side) â†’ **Save geometry**. The edge uses it from then on (no files to edit).
   Rotation of the videos: Claude checks it ("videos ready").

---

Timing thresholds are set on **Admin → Settings → Class timing percentages**. They use the same share of class progress for a recorded demo and a university class: for example, 11.11% is 10 minutes of a 90-minute class or about 40 seconds of a 6-minute demo. Response windows remain at least one minute so a student can complete verification.

## 2. Run the demo from the videos (the presentation): ONE double-click

1. Double-click **`demo\START-DEMO.bat`**. That is all. By itself it:
   - finds the videos in `demo\videos` (if there are two pairs it asks "1 or 2": type the number, Enter),
   - picks the class length from the video length (about 4Â¾ min â†’ 5-minute class, about 9Â½ min â†’ 10-minute class),
   - starts the face API in its own window (needed for Person 4's "Verify now"),
   - starts the class on the website, and opens the live camera view + the class's **Live dashboard** in the browser,
   - plays both videos as the door and room cameras until the class ends.
2. Sign in on the website as admin if the browser asks.
3. On the screen: the live camera view (boxes + names) and the **Live dashboard** (both open by themselves).
4. About 2â€“3 min in, **Person 4's phone gets "Verify now"**. Person 4 opens it, does the face check and scans the
   room QR code (Admin â†’ Demo â†’ Running now â†’ **Open class** shows it) â†’ **present**. Others who get the same message ignore it.
5. About 7 min in, the professor gets **"Count does not match"** (Person 3 left). Show it; do **not** press Start recheck.
6. The class ends by itself (5 or 10 min); the black window says "stopped". Expected:

| Person | Final |
|---|---|
| 1, 2 | present |
| 4 | present (self-verify); absent if they did not verify |
| 5 | late |
| 3 | absent (left and did not come back) |
| everyone else enrolled | absent |

The door camera marks attendance only in the first 17% of the class (75 min -> about 13 min, 10-min demo -> 1.7 min;
Admin → Settings → "Door camera marks attendance for"). Later arrivals are marked by the room camera or their phone; the door
still tracks exits and returns.

Someone who leaves without the door camera naming them is still marked absent at the end when the room camera
stopped seeing them and the room count is short (the professor is told and can change it).

Past demo classes and their results: Admin → Demo → **Demo history** (Open = every student and event).

If something goes wrong: take a photo of the black window and send it to Claude. Logs: `demo\logs\`.
Manual way (same thing, two steps): `scripts\run-video-demo.ps1 -Door <door.mp4> -Room <room.mp4>`, then Admin â†’ Demo â†’ 10 min.

---

## 2b. Live demo with the phones (no videos): ONE double-click
1. Phones on (IP Webcam), same Wi-Fi as the laptop. Double-click **`demo\START-LIVE-DEMO.bat`**, type **5**, **10** or **15**.
2. It starts the face API, a demo class of that length, the edge (live cameras) and opens the live view + Live dashboard.
3. **End class** (Live dashboard, class page or Admin -> Demo) first runs a ~30 s final room check, then press it again to close.
   Without it the final check runs by itself in the last minute. Close the window after the class.

**Which phone is the door, which the room?** In this order: (1) Operator page on the website: the camera picked as
*door (gate)* / *room (inside)*; (2) `GATE_CAMERA_SOURCE` / `INSIDE_CAMERA_SOURCE` in `apps\edge\.env`; (3) automatic: the first
phone found on the Wi-Fi is the door, the next one the room (swap them on the Operator page if wrong). Recorded demo: `door*` / `room*` file names.

## 3. Real classes and live demos with the phones: ONE double-click

1. Phone 1: **IP Webcam** â†’ Start server. iPhone: **IP Camera Lite** â†’ server on, main camera. Both on the **same
   Wi-Fi as the laptop**. No addresses to type: the laptop finds the phones by itself (searches every 2 minutes).
   Wrong way round (door shows the room)? Website: **Operator â†’ Devices â†’ edge-B204 â†’ door / room camera â†’ Use â€¦**
   (or type the address the camera app shows). "Back to automatic" undoes it.
   Picture sideways or upside down? Same page: **Turn it 0Â° / 90Â° / 180Â° / 270Â°** (applied within a minute).
   Camera test without a class: http://127.0.0.1:8090 shows the picture with face + body boxes (names only in a class).
2. Double-click **`START-CLASS.bat`** (project folder). By itself it:
   - checks both phone cameras (says which one is not reachable),
   - sends a picture from each camera to the website every 2 min (Operator â†’ Devices â†’ camera: draw the seat area,
     exit line and door side there; the edge applies it within a minute),
   - opens a window each for the broker, the face API, ingest and the edge (face + person models on the GPU),
   - opens the live camera view (http://127.0.0.1:8090) and the website. The live view also shows the
     **ESP32 door LED** on screen (we have no board): green = recognised, red = unknown face, amber = someone left.
   - **Both cameras follow faces and bodies** (blue boxes = bodies):
     | Camera | Face seen | Face never seen |
     |---|---|---|
     | Door (phone 1) | recognised â†’ present / late (LED green); unknown face, or a **photo / phone screen of a face** (anti-spoof check) â†’ LED red, not marked | "someone entered without a face" logged, LED red; the room count catches them |
     | Room (phone 2), someone walks out | that student is OUT â†’ absent at the end if they never come back | if their face was seen earlier in class: still that student (absent if not back); never seen: "someone left", professor gets the count alert near the end |
   Double-clicking it again is safe: parts that already run are reused.
   Anti-cheating rules (room camera):
   - marked at the door but **never seen in the room** â†’ "not seen in room" (professor reviews; status kept),
   - **self-verified** on the phone but not seen in the room within 10 min â†’ same,
   - an **unknown face sitting in the room** â†’ the professor gets "Unknown person in the room" (no picture stored).
   - the **room camera marks students too**: someone the door missed is marked when the room camera recognises them;
     "Verify now" goes only to students no camera could recognise. They verify with face + **tap your seat** on a
     map of the room (no QR needed; the QR on the class page stays as a backup).
   - **one phone per student**: the first "Verify now" registers that phone; another phone is refused.
     New phone? Admin â†’ People â†’ **Reset phone** on that student.
4. After a class: class page â†’ **Class summary â†’ Write summary** (who attended, left, needs review, at-risk).
   Written by Claude when `ANTHROPIC_API_KEY` is set in Vercel, otherwise a plain version.
3. Real classes start by themselves from the timetable. For a live demo: **Admin â†’ Demo â†’ IOT401-01 â†’**
   5 / 10 / 15 min (short clock) or **Full class** (normal rules).
4. To stop everything: close the four windows (broker, face-api, ingest, edge).

Demo timing (class-progress percentages):

| Rule | Percent | 90-minute class | 6-minute demo |
|---|---|---|---|---|
| Present until | 11.11% | 10 min | 40 sec |
| Late until | 33.33% | 30 min | 2 min |
| First count check | 11.11% | 10 min | 40 sec |
| Repeat count check | 5.56% | 5 min | 20 sec |
| Final count alert | Last 5.56% | Last 5 min | Last 20 sec |

Periodic checks follow the one-minute server tick (with stable room-count samples triggering checks sooner); verify and recheck windows have a one-minute minimum.

---

## 4. Everyday commands

| What | Command (in `C:\dev\smart-attendence-system`) |
|---|---|
| Website (production) | https://attendiq-rho.vercel.app â€” updates by itself after a push to GitHub |
| Website on the laptop | `cd apps\web; npm.cmd run dev` â†’ http://localhost:3000 |
| Classroom stack (broker, face-api, ingest, edge) | double-click `START-CLASS.bat` (or `scripts\start-live.ps1`) |
| Face API + tunnel only | `powershell -ExecutionPolicy Bypass -File scripts\start-face-api.ps1` |
| Simulator class | removed from the live database on 2026-11-23 (no simulated students left); `supabase/seed.sql` recreates them on a fresh setup |
| Remove demo / test classes | `powershell -ExecutionPolicy Bypass -File scripts\reset-demo.ps1` (type `RESET`) |
| Milestone PDF again | `python scripts\make-milestone-pdf.py` â†’ `docs\AttendIQ-Milestone-Report.pdf` |
| Documentary video (16:9, ~3.5 min) | `cd documentary; python make.py` → `documentary\AttendIQ_documentary.mp4` (see `documentary\README.md`) |
| Web tests | `cd apps\web; npm.cmd run lint; npm.cmd run typecheck; npm.cmd test` |
| Edge tests | `cd apps\edge; .\.venv\Scripts\python.exe -m pytest -q` |

Port 8000 is used by another program (bowlersense), so the face API runs on **8010**; the project broker on **1884**.

---

## 5. Later
- Optional: add `ANTHROPIC_API_KEY` in Vercel â†’ attendiq â†’ Settings â†’ Environment Variables (Claude-written class summaries; paid per use).
- After the presentation: delete the videos from `C:\videos` (they show faces).
- Rotate the Supabase secret key.
- Sync the Windows clock (Settings â†’ Time â†’ Sync now).

## Done
- 2026-11-24: End session runs a final room check first; edge auto-restarts after a crash; only one edge per laptop.
- 2026-11-23: deleted the 30 simulated students (+ their classes and records) and 2 test accounts; real people and the E2E test accounts kept.
- 2026-11-23: cameras found automatically on the Wi-Fi; choose / type a camera on the website (no fixed addresses).
- 2026-11-23: room camera marks attendance, back-row faces, two-camera exit, tap-your-seat verify, tidier admin, new dashboard panels.
- 2026-11-23: Admin â†’ Demo page (5 / 10 / 15 min / full class) and the video demo runner are live.
- 2026-11-23: one-click demo: `demo\START-DEMO.bat` + `demo\videos` folder.
