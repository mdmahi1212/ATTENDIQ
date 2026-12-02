# Bug Hunt — smart-attendence-system

**Date:** 2026-12-02 (Asia/Seoul)
**Repo:** `C:\dev\smart-attendence-system`
**Scope of this pass:** attendance rule engine (SQL migrations), edge Python decision/room/final-check logic, and the report/summary data paths.
**Not covered here:** authentication and authorization on API routes — assigned in parallel to Waffle, results to be appended.

**Status legend:** CONFIRMED = read in source, mechanism traced end to end. LIKELY = mechanism clear, trigger depends on runtime data. MINOR = real but low impact.

---

## Context

### What the system does

- Edge cameras post events (`GATE_ENTRY_RECOGNISED`, `GATE_PERSON_OUT`, `ROOM_SEEN`, `OCCUPANCY_UPDATED`, `CAMERA_OFFLINE`, ...).
- `public.apply_edge_events()` stores them in `edge_events` / `gate_events` / `occupancy_samples`.
- `public.record_evidence()` turns trusted evidence into `attendance.status` using `status_for_time()` (present / late / absent by arrival time).
- `public.finalize_session()` applies rules E, B, G and the "pending → absent" sweep at the end of class.
- `public.record_final_check()` stores the ~30 s end-of-class room snapshot.

### Already fixed in the working tree (uncommitted)

| File | Change |
|---|---|
| `apps/web/lib/supabase/paged.ts` (new) | `fetchAllRows()` pages past the PostgREST 1,000-row cap |
| `apps/web/lib/report-data.ts` | Report rows paged; held-class counter follows `from`/`to` and excludes simulated sessions |
| `apps/web/app/api/sessions/[id]/export/route.ts` | CSV export paged |
| `apps/web/app/professor/page.tsx` | 30-day attendance stat paged |
| `apps/web/app/admin/page.tsx` | Admin attendance series paged |

Verified at the time: TypeScript clean, ESLint clean on touched files, 5 report tests pass.

---

## Findings, worst first

### F1 — CONFIRMED — A late student can be upgraded to present by leaving and returning

Two defects combine. Both live in the `ROOM_SEEN` handling of `apply_edge_events()`.

**Defect a: `gate_out` is never cleared.**

`supabase/migrations/20261122200243_room_camera_attendance.sql:129`

```sql
perform public.add_attendance_flag(v_sess_id, v_student, 'gate_out');
```

Nothing removes it — not `record_evidence()`, not re-entry, not the web app. It is append-only for the life of the session.

**Defect b: `ROOM_SEEN` borrows an unrelated arrival time.**

`supabase/migrations/20261122200243_room_camera_attendance.sql:142-146`

```sql
select max(g.ts) into v_arr from public.gate_events g
 where g.session_id = v_sess_id and g.ts <= v_at and g.student_id is null
   and g.event_type in ('GATE_ENTRY_UNKNOWN', 'GATE_PERSON_IN');
perform public.record_evidence(v_sess_id, v_student, coalesce(v_arr, v_at), 'room', 'room_event', ...);
```

`v_arr` is the latest **unrecognised** door entry before the sighting — regardless of which person it was.

`record_evidence()` (`20261117170429_rule_engine.sql`) then does:

```sql
v_cand := public.status_for_time(p_session, p_at);
v_new  := case when status_rank(v_cand) > status_rank(a.status) then v_cand else a.status end;
...
first_seen_at = least(coalesce(a.first_seen_at, p_at), p_at)
```

**Failure scenario**

| Time | Event |
|---|---|
| 09:05 | Unknown person enters through the gate |
| 09:20 | Student arrives, recognised at the gate → `late` |
| 09:30 | Student steps out → `gate_out` flag added |
| 09:50 | Student returns, room camera recognises them |

The 09:50 sighting is recorded as evidence **at 09:05** → `status_for_time` returns `present` → rank 3 > 2 → status becomes `present`, and `first_seen_at` is rewritten to 09:05.

**Effect**

- Wrong final status (present instead of late).
- Wrong "minutes late" on every screen and in reports.
- Because `gate_out` lingers, the `ROOM_SEEN` branch re-fires for this student once a minute for the rest of class (`roomwatch.py` emits at most once per 60 s), each time inserting another `attendance_evidence` row.

**Fix**

1. In `record_evidence()` (or the `ROOM_SEEN` branch), clear `gate_out` when proof of return arrives: room sighting, self-verify, recheck, manual, appeal.
2. Bound the arrival lookup: only borrow an unknown entry within ~10 minutes before `v_at`, and only if it is the *most recent* gate event overall (no recognised entry between it and the sighting). Otherwise use `v_at`.
3. Regression test: the table above should end as `late`.

---

### F2 — CONFIRMED — Rule G can mark the whole class absent

`supabase/migrations/20261123163332_leavers_not_named.sql:103-109`

```sql
v_end_cnt := (s.final_check->>'people_in_room')::int - s.staff_count;
if v_end_cnt is null then
  select percentile_disc(0.5) within group (order by o.smoothed) - s.staff_count into v_end_cnt ...
end if;
select count(*) - v_end_cnt into v_excess from public.attendance
 where session_id = p_session and status in ('present', 'late');
```

`staff_count` defaults to 1 (`20261117165610_extensions_and_schema.sql:203`).

If the final room check reports `people_in_room = 0` — camera blocked, edge hiccup, an empty frame at the wrong moment — then `v_end_cnt = -1`, `v_excess = present_count + 1`, and the `limit v_excess` loop flags **every** present/late student as `left_no_return` (absent).

The inconsistency that gives it away: the same subtraction is clamped with `greatest(..., 0)` in the two other places it appears —

- `20261117170429_rule_engine.sql:608`
- `20261121173554_exit_camera_end_count_alert.sql:32`

— but not here, and not in the occupancy fallback on line 105.

**Fix**

- `greatest((s.final_check->>'people_in_room')::int - s.staff_count, 0)` and the same in the fallback.
- Skip Rule G when `v_end_cnt = 0` while `present + late > 0`: that combination is a sensor failure, not a mass exodus.
- Log `v_end_cnt` and `v_excess` in `audit_log.after` (it currently logs `not_in_room_at_end` count only, not the inputs).

---

### F3 — CONFIRMED — The "devices unhealthy → needs_review" safety net ignores the room camera

`supabase/migrations/20261123163332_leavers_not_named.sql:44-49`

```sql
v_offline := public.refresh_gate_offline(p_session, p_now);   -- filters camera = 'gate'
v_seen    := exists (select 1 from public.edge_events ev
                     join public.edge_devices d on d.id = ev.source_device_id
                     where d.room_id = s.room_id ...);
v_healthy := v_seen and v_offline <= v_window * 0.5;
```

- `refresh_gate_offline()` explicitly filters `coalesce(payload->>'camera','gate') = 'gate'` (`20261117170429_rule_engine.sql:155`), so room-camera downtime is never counted.
- `v_seen` is satisfied by **any** device in the room — the gate alone is enough.

So: room camera dies at 09:05, gate keeps posting → `v_healthy = true` → every still-`pending` student is written to `absent` with no `needs_review`, on the camera that actually decides room attendance.

**Fix**

- Compute room-camera offline time the same way (filter `camera = 'room'`, or `camera <> 'gate'`) and include it in `v_healthy`.
- Alternatively require at least one `ROOM_SEEN`/`OCCUPANCY_UPDATED` in the last 10 minutes before trusting absence.

---

### F4 — CONFIRMED — AI class summary reads only the first 1,000 rows

`apps/web/lib/class-facts.ts:32`

```ts
.limit(5000),
```

PostgREST caps a response at 1,000 rows, so `limit(5000)` reads 1,000. The 30-day history used to compute the at-risk list for `writeSummary()` is therefore truncated, so the AI summary can miss students who are actually at risk.

**Fix:** use the existing `fetchAllRows()` helper from `apps/web/lib/supabase/paged.ts` (with a stable `.order(...)`).

---

### F5 — MINOR — Gate decision accepts a mean below its own documented threshold

`apps/edge/edge/decision.py:58`

```python
if n < th.min_votes or contested or agg < th.accept * 0.9:
```

The docstring (lines 35-37) says the quality-weighted mean of the winner's crops must be `>= accept`. The code uses `accept * 0.9`, so a track can pass with a mean similarity below the acceptance threshold — exactly the "one lucky crop" case the guard was written to stop.

**Fix:** decide which is intended. If the 10% slack is deliberate, update the docstring and name the constant; if not, compare against `th.accept`.

---

### F6 — MINOR — Report rows and the held-class count use different simulation filters

`apps/web/lib/report-data.ts`

- Rows query (lines 28-42): no `is_simulation` filter; only simulated *profiles* are dropped later (line 62).
- Held-class count (line 53): `if (f.sim !== "1") sessionsQuery = sessionsQuery.eq("is_simulation", false);`

If a simulated session ever contains non-simulated students, their rows count in the percentage while that session is excluded from the "held classes" label.

**Fix:** apply the same `is_simulation` filter to the rows query, or filter it in `summarize()`.

---

## Observed but not filed as bugs

- **Rule G's reference point is the last `ROOM_SEEN` of the whole class** (`v_last_room`), not the end of class. If nobody is recognised late in the session, the rule has a stale reference and catches fewer leavers; if one student is recognised at the very end, everyone else's last-seen looks old and more students are flagged. It is intentional per the header comment, but it makes the rule's outcome depend on who happened to look up. Worth a data review before trusting it.
- **`attendance_evidence` grows by one row per `ROOM_SEEN`** (once a minute per student) and per re-entry. Harmless for correctness, but it inflates the table and any query that scans it.

## Checked and found clean

- `apps/web/lib/stats.ts` — `rateOf`, `dailySeries`, `atRisk` maths.
- `apps/web/lib/report.ts` — `summarize` formula and `pending`/`excused` handling.
- `apps/edge/edge/outbox.py` — idempotent on `event_id`; replay is safe because the server dedupes.
- `apps/edge/edge/finalcheck.py` — lock/window handling; p90 count choice is deliberate and documented.
- `refresh_gate_offline()` — window clamping is correct for offline-before-start and never-online cases.

## How these were found

Static reading plus targeted grep, no app run:

```powershell
# migrations of interest
Get-ChildItem C:\dev\smart-attendence-system\supabase\migrations -Filter *.sql

# append-only flags
Select-String -Path ...\*.sql -Pattern "gate_out"
Select-String -Path ...\*.sql -Pattern "v_end_cnt|v_healthy|v_arr"

# remaining PostgREST truncation
Select-String -Path ...\apps\web\lib\*.ts -Pattern '\.limit\('
```

## Suggested patch order

1. **F1** — clear `gate_out` + bound `v_arr`. Highest impact: it silently changes a correct `late` into `present`.
2. **F2** — clamp `v_end_cnt`, skip Rule G on a zero count. Highest blast radius.
3. **F3** — count room-camera downtime in `v_healthy`.
4. **F4** — swap `class-facts.ts` to `fetchAllRows`.
5. **F5 / F6** — small, do with the next cleanup.

All SQL fixes belong in one new migration (do not edit applied migrations), plus regression cases in `supabase/tests/rule_engine.test.sql`.

## API authentication audit

Originally assigned to Waffle; it stalled (provider timeout, no findings), so this slice was done here. All 21 `route.ts` files under `apps/web/app/api` were read.

Method: for each route, check whether it uses `createAdminClient()` (service role, bypasses RLS) and whether the caller is verified **before** any privileged read or write.

| Route | Privileged client | Caller check | Verdict |
|---|---|---|---|
| `edge/v1/events` | admin (rpc) | `requireDevice(["ingest","edge","simulator"])` | OK |
| `edge/v1/heartbeat` | admin (rpc) | `requireDevice` | OK |
| `edge/v1/face-api-url` | admin (rpc) | `authenticateDevice(["edge"])` | OK |
| `edge/v1/cameras` | admin | `requireDevice(["edge"])`, filtered by `device_id` | OK |
| `edge/v1/cameras/[kind]/snapshot` | admin | `requireDevice(["edge"])` + camera must belong to device | OK |
| `edge/v1/sessions/current` | admin | `requireDevice` + `room` must equal `device.room_id` | OK |
| `edge/v1/sessions/demo` | admin | `requireDevice(["simulator"])` | **SUSPICIOUS** — see A1 |
| `edge/v1/sessions/demo-class` | admin | `requireDevice(["edge"])` + section must be taught in the device's room | OK |
| `edge/v1/sessions/[id]/results` | admin | `requireDevice(["simulator"])` + `is_simulation` + room match | OK |
| `edge/v1/sessions/[id]/gallery` | admin | `requireDevice(["edge"])` + room match + live state | OK |
| `edge/v1/sessions/[id]/final-check` | admin (rpc) | `requireDevice(["edge"])` + room match | OK |
| `internal/push-dispatch` | admin | `x-webhook-secret` via `secretsMatch` (timing-safe; unset env → deny) | OK |
| `internal/retention` | admin | same | OK |
| `push/subscribe` | admin | `auth.getClaims()` | OK (endpoint moves between accounts by design) |
| `sessions/[id]/qr` | admin | user + MFA + professor/admin + `isSessionStaff` | OK |
| `sessions/[id]/export` | RLS client | user + MFA + professor/admin | OK |
| `reports/export` | RLS client | user + MFA + professor/admin | OK |
| `verify/[requestId]` | admin | user + student role + eligibility + window + device + attempts | OK |
| `verify/[requestId]/manual` | admin | user + student role + eligibility | OK |
| `verify/[requestId]/seats` | admin | user + student role + eligibility + window | OK |
| `face/enroll` | admin | user + student role + consent + enrollment state | OK |

**A1 — SUSPICIOUS — `edge/v1/sessions/demo` accepts a section from another room**

`apps/web/app/api/edge/v1/sessions/demo/route.ts:19-32`: the optional `section_id` from the request body is passed straight to `create_adhoc_session(p_room => device.room_id, p_section => section)` with no check that the section is taught in `device.room_id`. A simulator key from room A can create a session in room A using room B's section. Simulator-only and it cannot read data back across rooms, so this is an integrity issue, not an exfiltration one.

Fix: resolve `section_id` through `sections.room_id = device.room_id`, same as `demo-class` does.

**A2 — MINOR — verification attempts record the user-agent as `device_id`**

`apps/web/app/api/verify/[requestId]/route.ts:152` writes `request.headers.get("user-agent")` into `verification_attempts.device_id`. The real device id (`meta.data.device_id`) is validated at line 73 but never stored, so an audit cannot tell which phone made an attempt.

Fix: store `meta.data.device_id` and keep the user-agent in a separate column (or in `reason`).

Everything else in this slice is correctly gated: device keys are matched on a SHA-256 hash with a timing-safe compare, inactive devices are refused, and `secretsMatch()` denies when either side is missing.

## Parallel work

- **Waffle** — API auth audit: failed (provider timeout) after 19 tool calls, no findings. Slice completed above.
- **Rio** — first attempt misread the brief as "delete migration files" and produced nothing. Retried with four read-only questions; it independently confirmed the mechanisms behind F2 and F3:
  - `v_end_cnt` subtraction is **not** clamped, and `0 - 1 = -1` when the final check reports zero people.
  - `refresh_gate_offline` filters `coalesce(payload->>'camera','gate') = 'gate'` — gate only.
  - `v_seen` accepts **any** edge event from a device in the room, not a `ROOM_SEEN`.

  Caveat: Rio's quoted text matched, but its line numbers were wrong (it cited line 95 for `v_end_cnt`, which is line 103; and line 216 for the camera filter, which is ~155). The line numbers in this document are the ones verified directly.

- **F1 executable proof** — not run. `scripts/db/run-sql.mjs` needs `SUPABASE_DB_URL`; the repo has no `.env` with a database connection string, only the public Supabase URL and service key. F1 remains confirmed by code trace, not by test.
