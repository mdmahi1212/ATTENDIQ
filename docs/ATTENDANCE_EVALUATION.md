# Attendance evaluation (measured, 2026-12-05)

Method: the recorded demo (`demo/videos/door.mp4` + `room.MOV`, ~6 min, 6 students walking in/out) is played as a
live 7-minute class by `demo\START-DEMO.bat` (`python -m edge.demo`). Ground truth comes from the video itself
(room frames every 20 s) and the user's account. Result = `attendance` rows after the class is finalized.
Only measured numbers are listed; nothing here is a target.

## Ground truth
| Student | What happens in the video | Correct result |
|---|---|---|
| Fahad | walks in (~25 s, face not recognised at the door), stays | present |
| Sourav | walks in, stays | present |
| Tanim | walks in, goes out (~80 s), comes back (~127 s) | present |
| Refat | walks in, goes out (~120 s), comes back, stays (head down at the end) | present |
| Nahid | walks in (~39 s), leaves (~114 s), never back | absent (left) |
| jidan | walks in, leaves (~270 s), looks in at the door (~300 s), never back in the room | absent (left) |
| Fahim, Mahi | not in the video | absent |

## Results per run (students correct out of 8)
| Run (session) | Rules version | Correct | Wrong |
|---|---|---|---|
| e407ba2b (2026-12-04) | before the fixes | 5 | Refat absent, Nahid absent by count only (right by luck), Fahad (exit blamed) |
| 52a4912f (2026-12-05) | rule G review-only | 5 | Fahad late (arrival bug R3), Nahid present+review, Refat flagged |
| 90c1ab40 (2026-12-05) | + R3, R4, E4 | 7 | Nahid present+review |
| 90c1ab40 re-finalized (rolled back) | + R5 | **8** | — |
| e5caaed2 (live, R5 live) | + R5, E5 | 7 | jidan present+review (exit on a body named Fahad) |
| e5caaed2 + 90c1ab40 re-finalized | + R6 | **8 / 8 each** | - |
| e51105ab (live) | R1-R6 | 8 / 8 statuses | but Fahad showed "went out" (jidan's exit on his body), final count 3 of 4 |
| 13a062cc (live) | + R7, E6, E7 | 7 | jidan present+review (room camera never saw his exit) |
| 13a062cc re-finalized | + R8 | **8 / 8** | - (Fahad no marker, final count 4 named 4) |
| faa53364 (live, nothing re-run) | + R8, E8 | **8 / 8** | - (Fahad no marker; all 3 exits on his body doubted; final count 4) |
| **3f133dc4 (live, nothing re-run)** | + room sighting every 5 s, presence timeline | **8 / 8** | - (final count 4; 31-60 sightings per student) |

Root causes and fixes: `docs/ENGINEERING_AUDIT.md` (R1-R6, E1-E5, A1, D1).

## Event-level observations (run 90c1ab40)
- Door: 6 of 10 walk-ins named; the 4 others were unrecognised faces (cap / turned head, best score < 2 votes) or a
  body without a face. Every name given was correct (0 wrong identities).
- Room: every student who stayed was recognised in the room (`ROOM_SEEN`); hidden people made the YOLO count 3 with
  4 present at the end (now floored by recognised faces).
- Exits: 6 body exits; 2 correctly named, 2 left unnamed because the body carried a student still seated
  (swapped tracks), 1 named Refat (he did go out), 1 at the start of class.
- Transport: outbox empty at the end (`unsent 0`): no event lost.

## Local LLM review (qwen3.5:9b via Ollama, recommend mode)
Works end to end (~2 min per class after the prompt was compacted and thinking turned off). Its 3 proposals on these
runs were all **wrong** against the video (jidan → present twice, Refat → absent). It is therefore advisory only
(`mode: recommend`): proposals are shown on Admin → AI review and never change attendance by themselves.

## AI review after the 2026-12-07 fixes (recommend mode)
On 3f133dc4 (8/8 by the rules): `qwen2.5:3b` (Ollama, GPU) 10 s, 0 valid proposals. `opencode/big-pickle` (opencode,
cloud) 60 s, 1 proposal: jidan absent -> present (he looks in at the door after leaving and the room camera recognises
his face then) - wrong against the video, so it stays a recommendation. Before `room_presence` was added it also
proposed a second wrong change.

## Limits
One recording, 6 people, one room and camera placement. Door recognition fails for faces under caps or turned away;
those students are marked by the room camera instead. Swapped body tracks between neighbours still happen; the rules
now refuse to blame the wrong person and use the unnamed exit only when exactly one student vanished at that moment.
