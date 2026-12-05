# Engineering audit — attendance decisions (2026-12-05)

Scope: why the last demo (`e407ba2b`, 2026-12-04 00:21, log `demo/logs/demo-20261204-002103.txt`) gave wrong
results although the cameras labelled people correctly. Evidence = that session's `edge_events` + `attendance` rows.
Short by design; architecture is in `docs/ARCHITECTURE.md`, rules in `CLAUDE.md`.

## How a decision is made (pipeline)
Camera frame → SCRFD faces + YOLO11x bodies → ArcFace match (buffalo_l / glintr100) → face tracks (door) and
BoT-SORT body tracks named by face votes (room) → edge events (`GATE_ENTRY_RECOGNISED`, `GATE_PERSON_OUT`, `ROOM_SEEN`,
`OCCUPANCY_UPDATED`, final room check) → outbox/HTTP → `edge_events` → SQL rule engine (`apply_event`, `session_tick`,
`finalize_session`) → `attendance` (+ `attendance_evidence`, `audit_log`) → dashboard / demo report.
**A label on the live view is one frame's match; an event needs confirmation** (room: 3 matching frames over ≥ 8 s;
door: ≥ 2 agreeing crops). So "labelled on screen" does not by itself mean an event was recorded.

## Confirmed issues (with evidence) and fixes

| ID | Where | Observed | Root cause | Fix |
|---|---|---|---|---|
| R1 | `finalize_session` rule G (SQL) | Refat **absent** "not seen after 00:26; 3 people at the end", yet `ROOM_SEEN` Refat at 00:25:04 and 00:26:05 after his exit; Nahid same rule | A **people count** (3, occluded; 5 were seated) was used to decide **which** students left: the longest-unseen ones were marked absent | Migration `20261205000000_rule_g_review_only.sql`: status kept, flag `needs_review` + reason, professor asked to confirm. Applied 2026-12-05. |
| R2 | same | count can be ≤ 0 (`people_in_room - staff_count`) | no guard | same migration: rule G skipped when the end count ≤ 0 |
| E1 | `edge/bodyexit.py` `_other_leaver` | exit at 00:23:21 named Refat; the body had 97 Fahad sightings and 4 Refat | a doubted exit moved to any other face with ≥ 2 sightings | needs ≥ 25 % of the body's sightings (`OTHER_SHARE`); else "someone left" (test added) |
| E2 | `__main__` occupancy, `finalcheck.py` | final count 3 with 5 seated | YOLO misses people hidden behind others | count is never below the number of different students recognised by face in the last 60 s (`RoomWatcher.recent`) |
| E3 | `edge/roomwatch.py` | present students' last `ROOM_SEEN` was up to 60 s old | presence reported once a minute | every 30 s (`SEEN_EVERY_S`) |
| R3 | `apply_edge_events` room arrival (SQL) | Fahad **late** (run 52a4912f): face missed at the door at 05:29:46, arrival set to 05:29:57.95 | arrival = latest door `GATE_PERSON_IN` without a student, but every walk-in gets a nameless `GATE_PERSON_IN` before it is named: that one was Nahid's | only walk-ins whose track was not recognised within 30 s (`20261205020000`), applied |
| R4 | rule G window | Refat flagged for review: face last seen 85 s before the end (head down) | "unseen" threshold max(90 s, 4 %) too short for a seated student | max(150 s, 10 %) (`20261205030000`), applied |
| E4 | `edge/demo.py` | on-time walk-ins (Nahid at 39 s of video) marked late | the class started ~11 s before the video (models still loading) | the demo creates the class when the edge is ready (`edge.__main__.ON_READY`) |
| R5 | rule G | Nahid walked out at 05:42:22 on a body carrying Fahad's name (Fahad stayed): exit unnamed, Nahid only flagged | no way to tie an observed-but-unnamed exit to the one student who vanished then | a flagged student becomes absent (`left_no_return`) when an unnamed exit happened within 120 s after their last room sighting; one exit per student (`20261205040000`), applied |
| A1 | `claim_ai_review_job` (SQL) | edge AI review always HTTP 500 | table alias `j` clashed with the record variable `j` | alias renamed (`20261205050000`), applied; AI review set to `recommend`, live checks off (no LLM on the GPU during class), qwen3.5:9b after class |
| R6 | rule G exit match | jidan (run e5caaed2) left on a body named Fahad; Fahad was seen in the room later, jidan never: jidan only flagged | a named exit whose name was proven wrong was not usable for the match | exits whose named student is seen in the room > 20 s later count as unnamed (`20261205060000`), applied |
| E5 | `edge/camera.py`, `ai_review.py` | camera thread died on an OpenCV out-of-memory read; class ran blind | a 9B LLM stayed loaded after a review; any read exception killed the reader thread | read errors skip the frame (reopen after 20); LLM `keep_alive: 0`; no AI review while a class is live |
| D1 | database | Admin → AI review, class-timing (%) settings and edge AI routes fail on the live site | migrations `20261202090000_ai_attendance_review`, `20261202153910_percentage_class_timing` are committed but **never applied** (`schema_migrations` ends at 20261129111847) | apply both, then R1 (in file order). Applied 2026-12-05 (versions match the files). Fixed first: its new evidence-source check dropped `room_event` (108 existing rows; every room-camera mark would have failed). |

## Verified end to end (recorded demo, 2026-12-05, session 90c1ab40)
Ground truth from the room video (frame sheet every 20 s): present at the end = Fahad, Refat, Sourav, Tanim; left =
Nahid (~114 s), jidan (~270 s; seen at the door again, never back in the room). Result after the fixes (finalize
re-run in a rolled-back transaction with R5): all 8 students correct (Fahim, Mahi not in the video: absent).

## Checked, not a bug
- Event transport: the run ended with `unsent 0` (outbox empty); every event in the log is in `edge_events`.
- Door identity: all door recognitions in this run were the right person (margins ≥ 0.33).

## Hypotheses (not confirmed, not changed)
- Room face recognition misses seated students looking down for long periods → fewer `ROOM_SEEN`; body pings
  (`via: body`) cover confirmed students only.
- BoT-SORT `model: auto` features swap ids between neighbours (seen twice); a dedicated person-ReID model was tried as a
  door→room handoff and gave no separation; not benchmarked further.

## Not done (from the audit brief)
Full state-machine rewrite, YOLO26 / OSNet benchmarks, replay framework, new evaluation set: larger work; the fixes
above remove the confirmed wrong-absence paths first (Priority 0).

## Round 2 (2026-12-05, after user review of run e51105ab)
- **R7** Wrong "went out" marker / "Fahad left" line: a named exit is treated as someone else's when that student's face is
  recognised in the room from 5 s before to 15 s after it (real returns took 48-54 s). `exit_name_wrong()`, finalize
  drops the marker; the report says "the body was labelled X, but X was still in the room". Migration 20261205070000.
- **E6** Edge: an exit is not given to a student whose face the room camera's matcher saw during the 20 s wait
  (`BodyExitTracker.room_face_last`).
- **E7** Final count 3 with 4 present (one head down, no YOLO box): final check and live counter count students
  face-matched in the last 2 min who have not left.
- **R8** Rule G: when the final check NAMED every person it counted and an unseen student is not among them -> absent
  (left_no_return). Migration 20261205080000 (`record_final_check` stores `seen_ids`).
- **E8** Door: min face 40 px, detection score 0.5; a single crop >= 0.50 with a 0.25 lead is accepted (stranger max 0.37).
