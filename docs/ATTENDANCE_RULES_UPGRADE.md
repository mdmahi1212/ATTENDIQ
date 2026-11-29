# Attendance Rules Upgrade — Automated Attendance System: Final Technical Design

> Proposal from the user (2026-11-29). **Partly adopted 2026-11-29** (body-linked door tracks, quality-weighted + conflict-aware decisions, multi-window room evidence, final-check sightings; see PROGRESS.md). The rest is not adopted. Where it differs from the locked decisions in
> `CLAUDE.md` (Supabase + Next.js API routes instead of FastAPI/Docker, YOLO11x, Web Push, seat/QR self-verify),
> `CLAUDE.md` still wins until the user approves a change. See "Gap vs current system" at the end.

Recommended: a two-camera, event-driven facial recognition attendance system. It continuously monitors the
entrance and classroom, recognizes registered students, correlates identities across both cameras, and decides
attendance from evidence in both locations.

**Key decision:** the gate and classroom cameras must identify students **independently**. The classroom camera
must not depend on the gate having recognised everyone. This makes the system reliable when:

- a student enters through another entrance;
- the gate camera misses a face;
- a student arrives late;
- a student enters but never attends the lecture;
- a student leaves before the lecture finishes.

## 1. Architecture

| Block | Responsibilities |
|---|---|
| **Camera A · Gate** (continuous) | person detection, face detection, face quality filtering, face recognition, entry/exit events |
| **Central AI engine** | identity matching, cross-camera identity correlation, event processing, temporal verification, attendance decision engine |
| **Camera B · Classroom** (continuous or scheduled) | person detection, face detection, face recognition, multi-person tracking, repeated presence verification |
| **Database + attendance engine** | students, courses, schedules, camera events, attendance records, review queue |
| **Web application** | admin dashboard, professor dashboard, live monitoring, attendance management, reports |

Use a **modular monolith**, not microservices (two cameras, one small classroom). Keep the recognition engines as
independent Python modules so they can be split later.

## 2. Technology stack (as proposed)

| Layer | Technology | Responsibility |
|---|---|---|
| Language | Python 3.11 | AI/backend |
| Video | OpenCV | streams and frames |
| Person detection | YOLO11n | person localisation |
| Face detection | SCRFD | face localisation |
| Face recognition | ArcFace | identity embeddings |
| Face tracking | ByteTrack | track consistency |
| Face quality | OpenCV + metrics | reject unreliable samples |
| Matching | cosine similarity | identity matching |
| API | FastAPI | backend services |
| Database | PostgreSQL + pgvector | records + embedding search |
| Frontend | Next.js + TypeScript + Tailwind | dashboard |
| Realtime | WebSockets | live updates |
| Auth | JWT + roles | access control |
| Deployment | Docker Compose | local deployment |

Use InsightFace for SCRFD + ArcFace with a properly licensed model package; library and weights can have different
licences (check commercial-use terms).

## 3. Cameras and processing

### Camera A — continuous gate camera

Runs even when no class is running. Pipeline: capture (RTSP/IP) → YOLO person detection → SCRFD face detection
→ quality check (blur, tiny, occluded, bad angle) → ArcFace recognition → track association (ByteTrack + face
matching) → entry event (crossed the entrance line in the entry direction) → event storage (identity, time,
confidence, camera).

**Entry/exit:** don't count every recognised face as an entry. Use a virtual line or polygon; per track record the
side of the line, detect outside → inside movement, emit **one** entry event, ignore duplicates during the same
crossing, emit an exit on the opposite movement. If direction is unreliable, record a `gate_observation`, not an
entry.

```json
{
  "student_id": "STU001",
  "camera_id": "GATE_01",
  "event_type": "ENTRY",
  "timestamp": "2026-11-29T08:42:15",
  "recognition_confidence": 0.91,
  "track_id": 17,
  "quality_status": "GOOD"
}
```

(The confidence is illustrative, not a universal ArcFace threshold.)

### Camera B — small classroom camera

For 20–30 students with flexible seating: one high-resolution front camera that sees faces across the room, a
suitable focal length (not ultra-wide), stable lighting, tested at the furthest seat. 4K helps, but face size, lens,
angle and lighting matter more than resolution.

Pipeline: capture during lecture hours → detect people → detect faces → quality check → recognise → track →
temporal aggregation over independent time windows → per-student presence record.

**Flexible seating:** no assigned seats. Keep an identity-based presence registry:

```python
class ClassroomPresence:
    student_id: str
    first_seen: datetime
    last_seen: datetime
    observations: int
    distinct_time_windows: int
    recognition_scores: list
    track_ids: list
    status: str
```

Associate several track ids with one student when they are the same identity; never count simultaneous
conflicting identities as separate students. Do **not** use clothing colour as the primary identity.

## 4. Face recognition engine

### 4.1 Enrollment

Admin creates the profile → student completes authorised enrollment → several quality-controlled images → detect +
align → ArcFace embeddings → check the samples are one consistent identity → store approved embeddings (with model
version). Don't blindly average poor embeddings; keep several representative quality-approved ones.

### 4.2 Matching

Cosine similarity `S(A,B) = A·B / (‖A‖‖B‖)` of the live embedding against enrolled ones. The top match is **not**
automatically valid: use a calibrated acceptance threshold and unknown rejection. Outcomes:

- `MATCH` — strong, validated match
- `UNKNOWN` — no reliable match
- `REVIEW` — ambiguous or conflicting

Never hard-code 0.5 / 0.7 without evaluating on your own model, cameras and enrollment data.

### 4.3 Multiple-frame recognition

100 frames of one student are **not** 100 confirmations. Track the student, sample at controlled intervals, keep
quality-approved observations, aggregate across different time windows, check identity consistency.
Quality-weighted aggregate: `C_i = Σ w_j s_j / Σ w_j` (s = similarity, w = quality weight) — used together with
consistency checks and calibrated matching, not instead of false-match testing.

## 5. Cross-camera identity matching

Gate and classroom have different track ids and times; connect them by recognised student id.

Example (STU001): gate 08:42:15 verified → classroom 08:51:30 verified → several observation windows 08:51–09:05 →
**PRESENT**.

```python
def correlate_student(gate_events, classroom_events, student_id):
    gate_entry = find_valid_gate_entry(gate_events, student_id)
    classroom_presence = find_valid_classroom_presence(classroom_events, student_id)

    if gate_entry and classroom_presence:
        if gate_entry.timestamp <= classroom_presence.first_seen:
            return "CORROBORATED"
    if classroom_presence and not gate_entry:
        return "REVIEW_GATE_EVIDENCE_MISSING"
    if gate_entry and not classroom_presence:
        return "GATE_ONLY"
    return "NO_CONFIRMED_EVIDENCE"
```

Correlate within a configurable journey window. This correlates two identity **claims**; it cannot prove the
same physical person if either recognition is wrong, so confidence and conflict checks matter.

## 6. Attendance decision engine

Policy: **both gate and classroom evidence required** for automatic confirmation; manual review when a camera fails.

### 6.1 States

| State | Meaning |
|---|---|
| PENDING | evidence still being collected |
| PRESENT | gate and classroom verified |
| LATE | both verified, arrival after the late threshold |
| GATE_ONLY | gate verified, classroom not |
| CLASSROOM_ONLY | classroom verified, gate missing |
| REVIEW | ambiguous or conflicting recognition |
| ABSENT | no qualifying evidence by the deadline |
| EXCUSED | authorised administrative exception |

### 6.2 Example configuration (starting values, not policy)

Computer Networks: lecture 09:00–10:30 · gate evidence window 08:00–09:30 · attendance deadline 09:20 · late
threshold 09:10 · minimum classroom evidence span 2 min.

### 6.3 Rules

- **A — both cameras verify:** confirm gate entry, classroom identity and repeated classroom observations; first
  valid classroom time decides PRESENT or LATE.
- **B — gate yes, classroom no:** not present; keep GATE_ONLY; keep processing; at the deadline review or absent per
  policy.
- **C — classroom yes, gate no:** not automatically present under the strict policy; CLASSROOM_ONLY; check for a
  missed gate recognition / other entrance; allow manual verification.
- **D — conflict:** never pick the closest face blindly; REVIEW.

```python
def calculate_attendance(gate_verified, classroom_verified, classroom_duration,
                         first_seen, late_threshold, deadline_passed):
    if not deadline_passed:
        return "PENDING"
    if not gate_verified and not classroom_verified:
        return "ABSENT"
    if gate_verified and not classroom_verified:
        return "GATE_ONLY"
    if classroom_verified and not gate_verified:
        return "REVIEW"
    if classroom_duration < 120:
        return "REVIEW"
    if first_seen > late_threshold:
        return "LATE"
    return "PRESENT"
```

(Simplified; production must also handle conflicts, camera downtime, duplicate events, schedule changes and manual
overrides.)

### 6.4 Presence duration and leaving

One early recognition ≠ attended the whole lecture. Track first/last confirmed observation, distinct windows,
total observed time, long gaps, reappearance. A missing face is not "left" (occlusion, turned away). Use periodic
verification (one window every 30–60 s) with configurable occlusion tolerance; compute duration from intervals with
uncertainty, not "continuously present between first and last".

| Time | Event |
|---|---|
| 08:52 | first classroom recognition |
| 09:00 | confirmed again |
| 09:20 | confirmed again |
| 09:40 | not visible |
| 09:50 | confirmed again |
| 10:20 | confirmed again |

## 7. Backend modules

Camera Manager (RTSP, reconnection, frame queues) · Vision Engine (person/face detection, alignment, embeddings) ·
Recognition Engine (matching, unknown rejection, confidence aggregation) · Tracking Engine (ByteTrack, association,
duplicate prevention) · Event Engine (gate crossing, classroom observation, cross-camera correlation) · Attendance
Engine (schedule rules, evidence aggregation, status) · API + DB (FastAPI, PostgreSQL, WebSockets, auth).

Proposed layout:

```text
automated-attendance/
├── backend/app/
│   ├── main.py, config.py
│   ├── cameras/      camera_manager.py, rtsp_reader.py, frame_queue.py
│   ├── vision/       person_detector.py, face_detector.py, face_aligner.py, face_quality.py, embedding_generator.py
│   ├── recognition/  face_matcher.py, similarity.py, threshold_calibration.py, identity_validator.py
│   ├── tracking/     person_tracker.py, track_association.py
│   ├── events/       gate_crossing.py, classroom_presence.py, event_processor.py
│   ├── attendance/   engine.py, rules.py, evidence.py, reconciliation.py
│   ├── database/     models.py, repository.py, migrations/
│   ├── api/          students.py, cameras.py, courses.py, attendance.py, websocket.py
│   └── services/     enrollment.py, schedule.py, report.py
├── backend/tests/, requirements.txt, Dockerfile
├── frontend/         app/, components/, hooks/, services/, types/
├── database/schema.sql
├── models/README.md
└── docker-compose.yml, .env.example, README.md
```

AI processing stays separate from business logic (swap ArcFace without touching the attendance engine).

## 8. Database (logical schema)

```sql
CREATE TABLE students (id UUID PRIMARY KEY, student_number VARCHAR(30) UNIQUE NOT NULL,
  full_name VARCHAR(150) NOT NULL, department VARCHAR(100), active BOOLEAN DEFAULT TRUE);
CREATE TABLE face_embeddings (id UUID PRIMARY KEY, student_id UUID REFERENCES students(id),
  embedding VECTOR(512) NOT NULL, model_version VARCHAR(100) NOT NULL, quality_score FLOAT,
  created_at TIMESTAMPTZ DEFAULT NOW());
CREATE TABLE cameras (id UUID PRIMARY KEY, name VARCHAR(100), camera_type VARCHAR(20),
  location VARCHAR(100), active BOOLEAN DEFAULT TRUE);
CREATE TABLE courses (id UUID PRIMARY KEY, course_code VARCHAR(30), course_name VARCHAR(150));
CREATE TABLE enrollments (student_id UUID REFERENCES students(id), course_id UUID REFERENCES courses(id),
  PRIMARY KEY(student_id, course_id));
CREATE TABLE class_sessions (id UUID PRIMARY KEY, course_id UUID REFERENCES courses(id),
  start_time TIMESTAMPTZ, end_time TIMESTAMPTZ, late_threshold TIMESTAMPTZ);
CREATE TABLE camera_events (id UUID PRIMARY KEY, student_id UUID REFERENCES students(id),
  camera_id UUID REFERENCES cameras(id), session_id UUID REFERENCES class_sessions(id),
  event_type VARCHAR(30), observed_at TIMESTAMPTZ NOT NULL, confidence FLOAT, quality_score FLOAT,
  track_id VARCHAR(100));
CREATE TABLE attendance (id UUID PRIMARY KEY, student_id UUID REFERENCES students(id),
  session_id UUID REFERENCES class_sessions(id), status VARCHAR(30), first_seen TIMESTAMPTZ,
  last_seen TIMESTAMPTZ, gate_verified BOOLEAN DEFAULT FALSE, classroom_verified BOOLEAN DEFAULT FALSE,
  updated_at TIMESTAMPTZ DEFAULT NOW(), UNIQUE(student_id, session_id));
```

Also: `attendance_reviews`, `camera_health`, `audit_logs`, `system_settings`; migrations, indexes, FKs, event
dedup, event-table partitioning later. Privacy: no raw faces/video in permanent records without documented need;
restrict and encrypt biometrics; retention and deletion procedures.

## 9. API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/students | register student |
| POST | /api/students/{id}/enroll-face | enroll face |
| GET | /api/students | list students |
| POST | /api/courses | create course |
| POST | /api/sessions | schedule lecture |
| GET | /api/cameras | camera status |
| GET | /api/events | camera events |
| GET | /api/attendance | attendance |
| PATCH | /api/attendance/{id} | correct attendance |
| GET | /api/reviews | uncertain matches |
| POST | /api/reviews/{id}/resolve | resolve review |
| GET | /api/reports | analytics |
| WS | /ws/monitoring | live dashboard events |

```json
{ "type": "ATTENDANCE_UPDATED", "student_id": "STU001", "course": "CS101",
  "status": "PRESENT", "timestamp": "2026-11-29T08:55:00" }
```

The frontend receives events; it never processes video.

## 10. Frontend

- **Admin:** totals, active courses, attendance stats, camera health, recent activity.
- **Live monitoring:** gate + classroom feeds, overlays, recognised/unknown people, connection status.
- **Professor:** scheduled classes, attendance list, present/late/absent, review requests, manual corrections.
- **Student management:** registration, face enrollment status, course enrollment, history.

## 11. Hardware and deployment

Run AI locally (no cloud GPU). Ryzen 7 / i7, 16–32 GB RAM, RTX 3060 6 GB+, 1080p gate IP camera, 4K classroom
camera preferred, wired Ethernet, SSD, local PostgreSQL. The RTX 3060 laptop is fine for development; a dedicated
desktop for a permanent install.

Don't run every model on every frame (initial targets, benchmark both streams together):

| Operation | Frequency |
|---|---|
| Person detection | 5–10 FPS |
| Face detection | 3–5 FPS |
| Face recognition | when a quality face is available |
| Tracking | every processed frame |
| DB events | only on meaningful changes |
| Dashboard | event-driven |

Separate capture thread per camera, bounded queues, latest-frame processing, GPU inference, batched embeddings,
RTSP auto-reconnect; slow DB writes must never block capture. Network: protected camera network, HTTPS dashboard,
authenticated RTSP, firewall; never expose streams or PostgreSQL publicly.

## 12. Roadmap (21-day prototype)

1. Foundation (d1–2): env, OpenCV/Ultralytics/InsightFace, PostgreSQL + pgvector, FastAPI skeleton, camera tests.
2. Enrollment + recognition (d3–5): enrollment, detect/align, embeddings, matching, unknowns, evaluation.
3. Gate (d6–7): RTSP capture, person + face detection, ByteTrack, entry/exit line, events.
4. Classroom (d8–10): multi-face detection, tracking, identity association, aggregation, presence registry.
5. Attendance engine (d11–12): cross-camera matching, scheduling, present/late/absent, missing evidence, review.
6. Dashboard (d13–15): admin, professor, live events, tables, student/course management.
7. Integration (d16–18): both cameras, all modules, DB consistency, camera failures, end-to-end tests.
8. Evaluation (d19–21): real footage, accuracy, FAR/FRR, GPU optimisation, docs, demo.

## 13. Testing

| Test | Verify |
|---|---|
| Normal entrance | recognised, entry recorded |
| Multiple students | no identity confusion |
| Enters twice | duplicate entry prevented |
| Misses gate | classroom-only handled correctly |
| Gate yes, classroom missed | not automatically present |
| Sits anywhere | flexible seating works |
| Face partly hidden | no forced identity |
| Poor lighting | quality filter works |
| Look-alikes | false matches measured |
| Camera disconnects | recovery + event handling |
| Leaves temporarily | no immediate absence |
| Unknown person | rejected |

Report: face detection recall, FAR, FRR (at the operating threshold), gate entry precision/recall, classroom
presence detection rate, attendance decision accuracy vs independent ground truth, latency, camera uptime. Never
claim 99 % from a few test students.

## 14. Important improvements

- **A. Camera failure detection:** detect interruption, record downtime, notify admin, pause automatic absences
  for affected sessions, allow manual reconciliation.
- **B. Duplicate identity prevention:** identity-level dedup + conflicting-observation detection.
- **C. Unknown persons:** show "unknown", never the closest student.
- **D. Audit trail:** decision time, evidence references, original/updated status, who corrected, why.
- **E. Presentation attacks:** add PAD, test with printed photos and replayed video; passive CCTV liveness is not
  a guarantee. Biometrics need institutional authorisation, a lawful basis, a non-biometric alternative, access
  control, retention limits and deletion (important in South Korea).

## 15. Final decisions (as proposed)

| Decision | Choice |
|---|---|
| Cameras | 2 |
| Gate | continuous |
| Class size | 20–30 |
| Seating | flexible |
| Recognition / detection | ArcFace / SCRFD |
| Person detection | YOLO11n |
| Tracking | ByteTrack |
| Matching | cosine similarity |
| Cross-camera | student identity + timestamp correlation |
| Attendance | both cameras required |
| Uncertain | manual review |
| Backend / frontend | FastAPI / Next.js |
| Database | PostgreSQL + pgvector |
| Processing | local GPU |
| Deployment | Docker Compose |

## 16. Build first

1. Register 5–10 test students and generate embeddings.
2. Test recognition on both camera streams independently.
3. Match the same students across both cameras and generate verified attendance events.

Then build the database, rules and dashboard around them. Keep model, rules and camera processing independent.

---

## Gap vs current system (to decide before building)

| Topic | This proposal | Current system (`CLAUDE.md`) |
|---|---|---|
| Backend | FastAPI + WebSockets + JWT, Docker Compose | Next.js API routes + Supabase (Auth, Realtime, RLS), Vercel; pg_cron rule engine |
| Person model | YOLO11n | YOLO11x (YOLOv8n fallback) |
| Tracking | ByteTrack | BoT-SORT + ReID for bodies; IoU (+ proximity, 2026-11-29) for door faces |
| Automatic PRESENT | gate **and** classroom required | door OR room camera OR self-verify (room-only = method `room`; door-only = flag `unconfirmed`) |
| New states | GATE_ONLY, CLASSROOM_ONLY, REVIEW | present/late/absent/left_early/excused/pending + flags (`unconfirmed`, `needs_review`, `left_no_return`) |
| Classroom evidence | ≥ 2 min over distinct windows | any room-camera recognition |
| Camera-down safety | pause automatic absences | already: fail-safe → `needs_review` when gate offline > 50 % |
| Self-verify | not mentioned | phone face + liveness + seat tap / rotating QR |

Adopting "both cameras required" mainly changes the SQL rule engine (finalize) and the status/flag set; the
infrastructure swap (FastAPI/Docker) would replace locked decisions and needs the user's explicit approval.
