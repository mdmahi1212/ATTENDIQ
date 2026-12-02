# AGENTS.md — Smart Attendance (AIoT) project rules

Codex reads this file at the start of every session. Follow it strictly.

## What we are building
A university attendance system for an IoT course, mapped to the Cisco 7-layer IoT model:
- Gate camera (phone #1 via IP Webcam) → face recognition on the edge laptop → students marked present/late.
- Inside camera (laptop webcam or phone #2) → person count.
- Count > verified → push "verify now" to unmarked students → they verify on their phone with face + liveness + room QR (+ GPS).
- Exit (room camera, phone 2): a student crossing the exit line toward the door = `GATE_PERSON_OUT` - by face, or by BODY (BoT-SORT + ReID body ids carry the identity of the face seen earlier in class; user decision 2026-11-23, accepted risk of swapped tracks), or two-camera (a named body lost near the door + the door camera sees someone walk away within 10 s). At finalize, a present/late student whose last door event was OUT (no later re-entry, self-verify, recheck, room sighting or manual mark) becomes **absent** (flag `left_no_return`).
- Room camera recognition is attendance evidence (method `room`, user decision 2026-11-23): a student the door missed is marked when the room camera recognises them (arrival = last unrecognised door entry before). Marked at the door / self-verified but never seen in the room -> flag `unconfirmed` (professor review, status kept). Unknown face sitting in the room -> professor alert. Door faces get a passive anti-spoof check.
- Self-verify room proof = tap your seat (the room camera must see a person there) OR the rotating room QR (backup); one registered phone per student (admin can reset).
- Final count alert at the last **5.56% of the class** (5 min in a 90-minute class): if the room count ≠ students marked present → **professor alert only** (no automatic student notifications). The professor may press **Start recheck** on the live page → non-verifiers become `left_early` (counted absent by default policy). (User decision 2026-11-22; replaces the spec's automatic recheck at T_end − 10.)
- Admin / Professor / Student portals, appeals, reports, audit log.

The full spec is `docs/ARCHITECTURE.md`. It is the source of truth for behaviour, rules, schema, events and APIs.
Where this file and the spec disagree, THIS FILE wins (it contains later corrections).

## Locked architecture decisions (do not change without asking the user)
| Part | Choice |
|---|---|
| Web (all portals + API routes) | Next.js (App Router, TypeScript strict), Tailwind, shadcn/ui, PWA, deployed on Vercel |
| Auth / DB / Realtime / Storage | Supabase (Postgres + pgvector + PostGIS + pg_cron + pg_net), RLS on every table |
| Supabase client in Next.js | `@supabase/ssr` (NOT the deprecated auth-helpers) |
| Face embeddings | `apps/face-api`: Python 3.11 FastAPI + InsightFace `buffalo_l` + antelopev2 `glintr100` second recogniser (user decision 2026-11-29: both stored per photo as `embedding` / `embedding_v2`; matching uses v2 when the student has it, else v1) (CPU, onnxruntime). **Stateless compute only**: images in → embeddings + quality out. It has NO database credentials. |
| Edge AI | `apps/edge`: Python 3.11, OpenCV, InsightFace (gate), Ultralytics **YOLO11x** (inside count; user decision 2026-11-22, was YOLOv8n — kept as the light fallback); the edge's YOLO11x and InsightFace both run on the NVIDIA GPU when available (`apps/edge/requirements-gpu.txt`, `device: auto`), else CPU |
| LLM attendance audit | Optional local Ollama worker on the edge laptop. Admin selects an allowlisted model and Off / Recommend / Auto-apply mode. The worker gets structured event history only; Postgres remains authoritative and validates every automatic correction. |
| IoT messaging | MQTT (Mosquitto on the laptop). Edge publishes → `apps/ingest` subscribes → POSTs batches to Next.js `/api/edge/v1/events` with a device key |
| Push | Web Push (VAPID) with the `web-push` npm package inside a Next.js **Node runtime** route. Triggered by a Supabase database webhook on `notifications` insert. In-app inbox via Realtime is the fallback. |
| Rule engine | Postgres SQL functions, driven by `pg_cron` every minute (`session_tick()`). Vercel cron is NOT used. |
| Supabase Edge Functions (Deno) | Not needed. Never try to run InsightFace/ONNX in Deno. |
| Liveness | MediaPipe Face Landmarker (`@mediapipe/tasks-vision`) in the browser: random blink / turn-left / turn-right challenge |
| Room presence proof | Seat tap confirmed by the room camera, or the rotating QR: `HMAC_SHA256(qr_secret, session_id + ":" + floor(epoch_seconds/20))`, accept current + previous slot |

## Security rules
- The Supabase **service-role key** exists ONLY in server-side Next.js code (route handlers, server actions) and never in the browser, the edge laptop, the face-api, or git.
- Edge, ingest and simulator authenticate to Next.js with per-device API keys (stored hashed with SHA-256 in `edge_devices.api_key_hash`).
- Next.js → face-api calls carry `X-Face-Api-Secret` (shared secret env var). The browser never calls face-api directly.
- Every table has RLS enabled plus explicit policies. Views use `security_invoker = true`.
- Secrets live in `.env.local` / `.env` (gitignored). Every app ships a complete `.env.example`.
- Every admin/professor change to attendance goes to `audit_log` (by DB trigger, not app code).

## Time rules
- Store all timestamps as `timestamptz` (UTC). Timetable `time` columns are Asia/Seoul local time; convert with `AT TIME ZONE 'Asia/Seoul'`.
- Status timing always uses server time (DB `now()` or event `observed_at` from the NTP-synced edge), never the phone clock.
- Class-progress thresholds are percentages of the session's actual duration, configured at Admin → Settings → Class timing percentages. Defaults preserve the existing 90-minute thresholds; short video demos use the same percentages of their shorter session. Periodic timers round to minute resolution and student response windows have a one-minute minimum.

## Working rules for Codex
1. At the start of every session: read `AGENTS.md`, `PROGRESS.md`, and the relevant sections of `docs/ARCHITECTURE.md`.
2. Work ONE phase at a time from `BUILD_PROMPT.md`. Do not start the next phase until the current phase's gate passes and the user says continue.
3. Never claim something works unless you ran it and saw it work. If a check needs hardware or a human (phone, camera, walking through a door), say so explicitly and give the user exact test steps.
4. Never weaken, skip or delete a test to make it pass. Fix the code. If a test is genuinely wrong, explain why before changing it.
5. When unsure about a library API, read the installed package's types/README (`node_modules/<pkg>`, `pip show`, source) or the official docs. Do not guess function names or options.
6. Use the versions the official installers give today (`create-next-app@latest`, `pip install` without pins), then record the exact resolved versions in `PROGRESS.md` and pin them (`package-lock.json`, `requirements.txt` with `==`).
7. After each phase: run lint + typecheck + unit tests + build for every touched app; fix everything; update `PROGRESS.md`; `git commit -m "phase N: ..."`.
8. Keep files small and typed. No `any` in TypeScript unless commented why. Python uses type hints and `ruff`.
9. Ask the user before: adding a new paid service, changing a locked decision, deleting data, or anything that needs their accounts/keys.
10. The dev machine is Windows. Write PowerShell-compatible scripts (`scripts/*.ps1`) and use `pathlib` in Python. Avoid paths with spaces for the repo (recommend `C:\dev\smart-attendance`).
11. `INSTRUCTIONS.md` is the user's single instruction file (how to run, demo, filming, to-dos). Keep it SHORT and current: update it in the same commit as any change that alters how something is run or demoed.

## Commands (fill in as they are created)
- Web: `cd apps/web; npm run dev | npm run lint | npm run typecheck | npm test | npm run build | npm run e2e` (use `npm.cmd` / `npx.cmd` in PowerShell)
- Web e2e against the production build: `npm run build; npx next start -p 3100`, then `$env:E2E_BASE_URL='http://localhost:3100'; npx playwright test`
- DB: `npx supabase db push`; types: `npx supabase gen types typescript --linked > apps/web/lib/database.types.ts` (or the Supabase MCP `generate_typescript_types`)
- SQL tests: `scripts\test-db.ps1` (needs `SUPABASE_DB_URL`) — files in `supabase/tests/*.test.sql`, each rolled back
- Python apps (`apps/face-api`, `apps/edge`, `apps/ingest`, `apps/simulator`): `.\.venv\Scripts\activate; ruff check .; pytest`
- Gate 7 live check: `cd apps/simulator; $env:SIM_LIVE='1'; .\.venv\Scripts\python.exe -m pytest tests\test_gate7_live.py`
- Start everything on the laptop: `powershell -ExecutionPolicy Bypass -File scripts\start-classroom.ps1 [-MqttPort 1884] [-FaceApiPort 8010]` (use -FaceApiPort when another program holds 8000)
- Face API + tunnel only: `powershell -ExecutionPolicy Bypass -File scripts\start-face-api.ps1`
- Simulator: `cd apps/simulator; .\.venv\Scripts\python.exe -m simulator run [--direct] [--finalize] [--script scripts/mismatch.yaml --hold-minutes 3]`
- Device key (+ MQTT user): `powershell -ExecutionPolicy Bypass -File scripts\new-device-key.ps1 -DeviceId <uuid> [-Apply] [-MqttUser <name>]`
- Reset demo data: `powershell -ExecutionPolicy Bypass -File scripts\reset-demo.ps1`
- Push web env to Vercel: `cd apps/web; node scripts/push-vercel-env.mjs`

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
