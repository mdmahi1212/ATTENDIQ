# AttendIQ: smart attendance with IoT and edge AI

IoT course final project (pair): **Mohammad Mahi Imran Tushar (24013610)** and **Fahimur Rahman**.
Live portal: https://attendiq-rho.vercel.app · Code: https://github.com/mdmahi1212/ATTENDIQ

## In 3 minutes (for non-engineers)

**The problem.** Calling the roll wastes class time, and phone check-in apps are easy to cheat: GPS or Bluetooth
proves where a *phone* is, not who is sitting in the seat. A friend can answer for you or carry your phone in.

**What AttendIQ does.** Two cameras and a laptop in the classroom take attendance by themselves:

1. **Door camera** recognises each student walking in (two face models must agree, and a photo or screen is rejected)
   and marks them *present* or *late*.
2. **Room camera** counts people and checks faces every 5 seconds, so students the door missed are still found.
3. **If the numbers don't match**, students who were not marked get a "verify now" message on their phone and prove it
   with a face + liveness check and by tapping their seat (or scanning the room QR code).
4. **If someone leaves and does not come back**, they end up *absent*; unclear cases go to the professor.
5. **After class**, a small local AI agent reads the event log, writes a summary and suggests fixes. A person decides.

Professors see a live dashboard and a report; students see their own record and can appeal; every change is logged.
No video leaves the room: only small events go to the cloud.

**Does it work?** On our recorded 7-minute class with 8 students: **8 of 8 correct on each of the last 3 runs**
after our fixes (24/24), and **0 wrong names** from face recognition. It is one small test; see the honest list of
misses in [docs/RUBRIC_EVALUATION.md](docs/RUBRIC_EVALUATION.md).

**Watch it:** the 1:30 video with the live demo is embedded in the final deck (`presentation/`) and built by
`documentary/`.

## The end-to-end loop (replay → event → agent → action)

```
recorded videos / phone cameras ─► edge laptop (InsightFace, YOLO11x, BoT-SORT) ─► MQTT (Mosquitto, campus/B204/…)
   ─► ingest ─► Next.js API ─► Supabase SQL rule engine ─► actions: mark present/late/absent, "verify now" push,
   professor alert, door LED signal (ESP32) ─► after class: Qwen AI review ─► admin applies or rejects each suggestion
```

Run it from the recorded class: double-click `demo\START-DEMO.bat` (details in [INSTRUCTIONS.md](INSTRUCTIONS.md)).
Without cameras: `cd apps\simulator; .\.venv\Scripts\python.exe -m simulator run` publishes a fake class over MQTT.

## AI models we use

| Model | Job |
|---|---|
| SCRFD det_10g (InsightFace) | find faces |
| ArcFace w600k_r50 (buffalo_l) + glintr100 (antelopev2) | recognise faces; both must agree |
| InsightFace liveness.onnx | reject a photo or a screen |
| YOLO11x (YOLOv8n as light fallback) | find and count people |
| BoT-SORT + ReID | follow bodies to see who walks out |
| MediaPipe Face Landmarker (in the browser) | phone liveness: blink, turn left/right |
| Qwen 2.5 3B via Ollama (Qwen 3.5 9B tested) | AI review agent |

### The AI agent: tools, reasoning, human approval
- **Input (read-only):** the class's event log and current statuses. It has no database credentials.
- **Output:** one JSON finding per doubtful student: proposed status, confidence, a written reason and the evidence
  event ids. Findings are stored in `ai_review_findings` with the model name and prompt version.
- **Human approval:** default mode is `recommend`; an admin applies or rejects each finding (Admin → AI review).
  Auto-apply exists (confidence ≥ 0.98) but is off, because a small model still makes mistakes (all 3 of its
  suggestions in our test runs were wrong). Manual, appealed, excused, left-early and locked records are never
  touched, and every attendance change is written to `audit_log` by a database trigger.

## Accuracy (measured, small samples)

| What | Result |
|---|---|
| Final attendance, recorded 7-min class, 8 students | 8/8 on each of the last 3 runs (24/24); 79/88 over all 11 runs including the buggy early ones |
| Face recognition on our footage (6 people, 9,027 stranger pairs) | 0 % wrong person accepted; 1.3 % (buffalo_l) / 5.3 % (glintr100) right person missed |
| Door camera in the class | 6 of 10 walk-ins named, all correct; the room camera found the rest |
| Printed-photo attack | 0 of 59 frames scored live by the anti-spoof model |
| Edge sees face → `present` in the database | 0.99 s |
| Network outage | 112/112 events delivered after recovery |

Full list with the misses and false alarms: [docs/RUBRIC_EVALUATION.md](docs/RUBRIC_EVALUATION.md),
[docs/ATTENDANCE_EVALUATION.md](docs/ATTENDANCE_EVALUATION.md), [docs/face-eval.md](docs/face-eval.md),
[docs/TESTING.md](docs/TESTING.md).

## AI-use statement

- **Claude Code** (Anthropic) helped us write and debug code, tests and documentation, and build the slides and the
  video. We designed the system, chose the architecture and the attendance rules, set up the cameras, recorded
  and checked the demo class against what really happened, and reviewed the code it wrote. Both of us can explain
  every part.
- **Qwen** (local, via Ollama) is part of the product: the advisory attendance agent described above.
- The video narration uses a Microsoft text-to-speech voice (edge-tts).

## Docs

- Spec (source of truth for behaviour): [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Project rules and locked decisions (override the spec): [CLAUDE.md](CLAUDE.md)
- How to run, demo and film: [INSTRUCTIONS.md](INSTRUCTIONS.md)
- Rubric self-check: [docs/RUBRIC_EVALUATION.md](docs/RUBRIC_EVALUATION.md)
- Cisco 7-layer mapping: [docs/CISCO_LAYERS.md](docs/CISCO_LAYERS.md)
- Build plan by phase: [BUILD_PROMPT.md](BUILD_PROMPT.md); status and versions: [PROGRESS.md](PROGRESS.md)

## Using another MQTT broker (e.g. the shared class broker)

Nothing about the broker is in the code. Set `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD`, `MQTT_TLS`
(and `MQTT_CA_FILE`) in `apps/edge/.env`, `apps/ingest/.env` and `apps/simulator/.env`. Topics are
`campus/<room>/gate/event`, `campus/<room>/inside/occupancy`, `campus/<room>/device/heartbeat`,
`campus/<room>/gate/feedback` and `campus/<room>/control`; payloads are in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) → "MQTT topics".

## Layout

```
apps/web/          Next.js PWA: admin, professor, student portals + all HTTP APIs (Vercel)
apps/face-api/     FastAPI + InsightFace, stateless: /embed, /health
apps/edge/         Python edge node: gate + occupancy pipelines, MQTT, SQLite outbox, heartbeat
apps/ingest/       Python MQTT subscriber -> POST /api/edge/v1/events (device key)
apps/simulator/    Python CLI: fake students/events/occupancy over MQTT (simulation=true)
firmware/esp32-door-led/   ESP32 door LED (PubSubClient)
supabase/          migrations, seed.sql, SQL tests
infra/mosquitto/   broker config + ACL (passwd is gitignored)
scripts/           PowerShell helpers (start-classroom, new-device-key, reset-demo, test-db)
```

## Prerequisites (Windows)

| Tool | Version | Install |
|---|---|---|
| Node.js | ≥ 20 | https://nodejs.org |
| Python | 3.11.x (via `py -3.11`) | python.org installer; coexists with other versions |
| Git | any recent | `winget install --id Git.Git -e` |
| Supabase CLI | via `npx supabase` | no install needed |
| Mosquitto | 2.x | `winget install --id EclipseFoundation.Mosquitto -e` |
| cloudflared | latest | `winget install --id Cloudflare.cloudflared -e` |
| MSVC Build Tools | 2022 | only if an InsightFace wheel has to compile |
| Docker Desktop | optional | enables `npx supabase test db` locally |

## Secrets

Every app has a committed `.env.example`. Copy it to `.env` (Python apps, repo root) or
`.env.local` (web) and fill it in. Never commit real values. The Supabase service-role key
lives only in `apps/web` server code.

## Database (Phase 1)

- Migrations: `supabase/migrations/` (apply with `npx supabase db push` after `npx supabase link`).
- Seed: `supabase/seed.sql` (demo university, room B204, 30 simulated students; idempotent).
- Tests: `scripts\test-db.ps1` (pgTAP, each file rolled back) and `scripts\test-db.ps1 -Replay`
  (drops everything, replays all migrations + seed from zero, checks, rolls back).
  Needs `SUPABASE_DB_URL` in the repo-root `.env`.
- Device keys: `scripts\new-device-key.ps1 -DeviceId <uuid> [-Apply]`.

## Web app (Phases 2–3)

- Live: https://attendiq-rho.vercel.app (Vercel project `attendiq`, deploys `main` of https://github.com/mdmahi1212/ATTENDIQ).
- Local: `cd apps/web; npm run dev | npm run lint | npm run typecheck | npm test | npm run build | npm run e2e`
  (on Windows PowerShell with script execution disabled, use `npm.cmd` / `npx.cmd`).
- Env: `apps/web/.env.local` (gitignored). Push it to Vercel with `node scripts/push-vercel-env.mjs` (Vercel CLI login needed).
- Push webhook secret: `node scripts/rotate-webhook-secret.mjs` sets it in the DB, Vercel and `.env.local` together; then redeploy.
- Icons: `node scripts/make-icons.mjs` regenerates `public/icons/*.png`.

## Quick start (fresh Windows laptop -> running demo)

Assumes the Supabase project and the Vercel deployment already exist (they do: https://attendiq-rho.vercel.app).
For a brand-new Supabase project apply `supabase/migrations/*` + `supabase/seed.sql` first (`npx supabase db push`).

1. **Tools**: Node ≥ 20, Python 3.11 (`py -3.11`), Git, Mosquitto, cloudflared (see Prerequisites). Clone to a path
   without spaces, e.g. `C:\dev\smart-attendance`.
2. **Web app (only for local development; production is Vercel)**
   ```powershell
   cd apps\web; npm.cmd ci; copy .env.example .env.local   # fill Supabase URL/keys, VAPID, FACE_API_SECRET, PUSH_WEBHOOK_SECRET
   npm.cmd run dev                                          # http://localhost:3000 (copies the MediaPipe runtime first)
   ```
3. **Python apps** (one venv each)
   ```powershell
   cd apps\face-api;  py -3.11 -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; copy .env.example .env
   cd ..\ingest;      py -3.11 -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; copy .env.example .env
   cd ..\simulator;   py -3.11 -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; copy .env.example .env
   cd ..\edge;        py -3.11 -m venv .venv; .\.venv\Scripts\pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt; copy .env.example .env; copy config.example.yaml config.yaml
   ```
   Windows **Smart App Control** blocks onnxruntime's DLLs; it must be off (Windows Security → App & browser control).
4. **Secrets**: `apps\face-api\.env` `FACE_API_SECRET` = the same value as in `apps\web\.env.local` and Vercel.
   Device keys + MQTT users (printed once; put them in each app's `.env`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\new-device-key.ps1 -DeviceId e0000000-0000-4000-8000-000000000001 -MqttUser edge-B204       # EDGE_DEVICE_KEY
   powershell -ExecutionPolicy Bypass -File scripts\new-device-key.ps1 -DeviceId e0000000-0000-4000-8000-000000000002 -MqttUser ingest-B204     # INGEST_DEVICE_KEY
   powershell -ExecutionPolicy Bypass -File scripts\new-device-key.ps1 -DeviceId e0000000-0000-4000-8000-000000000003 -MqttUser simulator-B204  # SIM_DEVICE_KEY
   ```
   (The key hash goes into `edge_devices` with `-Apply` (needs `SUPABASE_DB_URL`) or via Operator → Devices → rotate key.)
5. **Models**: the first face-api start downloads buffalo_l (~280 MB) and the liveness addon; glintr100 goes in
   `models\antelopev2\` under the same InsightFace folder (without it only buffalo_l is used). YOLO11x weights
   (`yolo11x.pt`) are downloaded by Ultralytics on the edge's first run. GPU: `pip install -r requirements-gpu.txt`.
6. **Phone #1**: install IP Webcam, Start server, set `GATE_CAMERA_SOURCE=http://<phone-ip>:8080/video` in `apps\edge\.env`.
7. **Run the classroom stack** (Mosquitto, face-api + tunnel, ingest, edge — each in its own window, logs in `logs\`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\start-classroom.ps1 -MqttPort 1884
   ```
   (`-MqttPort 1884` while the Mosquitto Windows service holds 1883.) The face-api script publishes its tunnel URL to
   the web app automatically.
8. **Try it**: Admin → Demo → *Full class* (or 5 / 10 / 15 min); open it from the dashboard; walk past phone #1; or run the
   simulator: `cd apps\simulator; .\.venv\Scripts\python.exe -m simulator run`. Full walkthrough: `docs/DEMO_SCRIPT.md`.
9. **Reset before a demo**: `powershell -ExecutionPolicy Bypass -File scripts\reset-demo.ps1`.

More: `docs/TESTING.md` (every test + metrics), `docs/CISCO_LAYERS.md` (layer mapping), `apps/face-api/README.md`,
`firmware/esp32-door-led/README.md`, troubleshooting in `PROGRESS.md`.
