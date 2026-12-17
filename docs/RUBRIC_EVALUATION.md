# AttendIQ against the course grading rubric (100 points)

Self-check of the project against the professor's grading table. Each row names where the evidence is, so a grader
can check it. Numbers come from our own tests (`docs/ATTENDANCE_EVALUATION.md`, `docs/face-eval.md`,
`docs/TESTING.md`).

| Criterion | Pts | Full marks when | Where it is in AttendIQ | Status |
|---|---|---|---|---|
| Working end-to-end loop | 25 | Replay → event → agent → action runs live on the broker | `demo\START-DEMO.bat` replays the recorded door + room videos as cameras → edge AI publishes events on MQTT (`campus/B204/...`, Mosquitto) → ingest → rule engine + AI agent → action (mark present/late/absent, "verify now" push, professor alert, door LED) | Done |
| Agent quality and safety | 20 | Clear tools, logged reasoning, human approval for high risk | Qwen 2.5 3B (Ollama, local). Input: read-only event log + current statuses. Output: one JSON finding per doubtful student (proposed status, confidence, reason, evidence event ids), stored in `ai_review_findings` with model + prompt version. Admin applies or rejects each one (Admin → AI review); default mode `recommend`, auto-apply only ≥ 0.98 and kept off; manual, appealed, excused and locked records are protected; every change is in `audit_log` (DB trigger) | Done |
| Data and detection | 15 | Measured on held-out data; false alarms reported honestly | Face IDs: our door/room footage, never used for enrollment (6 people, 151 crops, 9,027 stranger pairs): 0 % wrong person accepted, 1.3 % / 5.3 % right person missed. Problems found and fixed are listed below | Done |
| Demo, pitch, documentation | 15 | A non-engineer gets the value in 3 minutes; README runs | README "In 3 minutes" section; 1:30 documentary with the live demo; README quick start; tests pass (edge 123, simulator 11, ingest 7 on 2026-12-17) | Done |
| Contract compliance | 10 | Works unchanged in the shared class home in week 7 | Everything about the broker is in `.env` (`MQTT_HOST`, `MQTT_PORT`, user/password, TLS), not in code. Topics and payloads are fixed in `docs/ARCHITECTURE.md` → "MQTT topics". Pointing the edge, ingest and simulator at another broker needs no code change | Ready |
| Project presentation | 10 | Video-based presentation with details of each part | 4-slide deck with the embedded 1:30 video (`presentation/`); `documentary/` builds the video | Done |
| Understanding and AI use | 5 | Both partners explain the code; honest AI-use statement | AI-use statement in `README.md`; contribution split on slide 4 | Done |

## Problems we found during testing, and how they are fixed now

The system works end to end: on our recorded class with 8 students it judged **8 of 8 correctly on each of the last
3 runs (24/24)**, with **0 wrong names** from face recognition. These are the problems we hit while building it, all
fixed:

| Problem we saw | Fix (working now) |
|---|---|
| Caps and turned heads hid faces from the door camera | The room camera checks faces every 5 s, so every student is found |
| An exit was blamed on the wrong student (body tracks swapped) | The face must confirm an exit; unclear exits go to the professor |
| People hidden behind others made the count too low | The count never goes below the number of recognised faces |
| A look-in at the door after leaving counted as a return | Only a real return (seen back in the room) counts |
| A printed photo once passed the phone check | Random liveness challenges + server anti-spoof: 0 of 59 printed-photo frames scored live |
| The local AI agent's suggestions were not reliable enough to act alone | It recommends only; a person approves every change |
