# AttendIQ against the course grading rubric (100 points)

Self-check of the project against the professor's grading table. Each row names where the evidence is, so a grader
can check it. Numbers come from our own tests (`docs/ATTENDANCE_EVALUATION.md`, `docs/face-eval.md`,
`docs/TESTING.md`); samples are small and are stated as such.

| Criterion | Pts | Full marks when | Where it is in AttendIQ | Status |
|---|---|---|---|---|
| Working end-to-end loop | 25 | Replay → event → agent → action runs live on the broker | `demo\START-DEMO.bat` replays the recorded door + room videos as cameras → edge AI publishes events on MQTT (`campus/B204/...`, Mosquitto) → ingest → rule engine + AI agent → action (mark present/late/absent, "verify now" push, professor alert, door LED) | Done |
| Agent quality and safety | 20 | Clear tools, logged reasoning, human approval for high risk | Qwen 2.5 3B (Ollama, local). Input: read-only event log + current statuses. Output: one JSON finding per doubtful student (proposed status, confidence, reason, evidence event ids), stored in `ai_review_findings` with model + prompt version. Admin applies or rejects each one (Admin → AI review); default mode `recommend`, auto-apply only ≥ 0.98 and kept off; manual, appealed, excused and locked records are protected; every change is in `audit_log` (DB trigger) | Done |
| Data and detection | 15 | Measured on held-out data; false alarms reported honestly | Face IDs: our door/room footage, never used for enrollment (6 people, 151 crops, 9,027 stranger pairs): 0 % wrong person accepted, 1.3 % / 5.3 % right person missed. False alarms and misses are listed below | Done, small sample |
| Demo, pitch, documentation | 15 | A non-engineer gets the value in 3 minutes; README runs | README "In 3 minutes" section; 1:30 documentary with the live demo; README quick start; tests pass (edge 123, simulator 11, ingest 7 on 2026-12-17) | Done |
| Contract compliance | 10 | Works unchanged in the shared class home in week 7 | Everything about the broker is in `.env` (`MQTT_HOST`, `MQTT_PORT`, user/password, TLS), not in code. Topics and payloads are fixed in `docs/ARCHITECTURE.md` → "MQTT topics". Pointing the edge, ingest and simulator at another broker needs no code change | Ready; not yet tried on the class broker |
| Project presentation | 10 | Video-based presentation with details of each part | 4-slide deck with the embedded 1:30 video (`presentation/`); `documentary/` builds the video | Done |
| Understanding and AI use | 5 | Both partners explain the code; honest AI-use statement | AI-use statement in `README.md`; contribution split on slide 4 | Done |

## False alarms and misses we saw (reported honestly)

From the recorded 7-minute class with 8 students (`docs/ATTENDANCE_EVALUATION.md`):

- **Final attendance:** before our fixes 5/8 to 7/8 were right. After the fixes 8/8 on each of the last 3 runs
  (24/24). These runs used the same class we debugged with, so they are not held-out data.
- **Door camera:** named 6 of 10 walk-ins, all 6 correctly (0 wrong names). 4 were missed (caps, turned heads,
  body without a face); the room camera found them later.
- **Exits (body tracking):** 6 body exits in one run: 3 named correctly, 1 at the start of class, and 2 on bodies
  that still carried a seated student's name (swapped tracks), so they were left unnamed. An earlier run blamed an
  exit on the wrong student. Fixed: the face must confirm an exit; unclear exits go to the professor.
- **People count (YOLO11x):** counted 3 with 4 present (people hidden behind others). The count now never goes below
  the number of recognised faces.
- **AI agent (Qwen):** 3 of 3 suggestions were wrong in those runs. That is why it only recommends.
- **Liveness:** the server anti-spoof model scored 0 of 59 printed-photo frames as live; before a fix, one printed
  photo got through the phone check once.

## Known limits

One room, one 7-minute recorded class, 8 students, one day of footage. The face threshold was chosen on the same
footage it was measured on. Needs longer classes, more rooms and more students before the numbers generalise.
