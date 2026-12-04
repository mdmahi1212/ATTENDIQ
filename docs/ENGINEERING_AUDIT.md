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
| D1 | database | Admin → AI review, class-timing (%) settings and edge AI routes fail on the live site | migrations `20261202090000_ai_attendance_review`, `20261202153910_percentage_class_timing` are committed but **never applied** (`schema_migrations` ends at 20261129111847) | apply both, then R1 (in file order). Applied 2026-12-05 (versions match the files). Fixed first: its new evidence-source check dropped `room_event` (108 existing rows; every room-camera mark would have failed). |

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
