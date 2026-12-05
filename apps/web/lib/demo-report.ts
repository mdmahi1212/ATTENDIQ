/**
 * Plain-language event log for a finished (demo) class: what the door and room cameras reported, in order.
 * Pure (unit-tested); the page loads edge_events + staff notifications and passes them in.
 */

export type RawEvent = { event_type: string; observed_at: string; payload: Record<string, unknown> | null };
export type LogLine = { at: string; kind: "in" | "out" | "room" | "alert" | "unknown" | "info"; text: string };

const pct = (v: unknown) => (typeof v === "number" ? v.toFixed(2) : "?");

/** One line per meaningful event; repetitive ones (heartbeats, counts, body presence pings) are left out. */
export function describeEvent(e: RawEvent, name: (id: string) => string): LogLine | null {
  const p = e.payload ?? {};
  const sid = typeof p.student_id === "string" ? p.student_id : null;
  const who = sid ? name(sid) : null;
  const at = e.observed_at;
  switch (e.event_type) {
    case "GATE_ENTRY_RECOGNISED":
      return { at, kind: "in", text: `${who} walked in (door camera, match ${pct(p.score)})` };
    case "GATE_ENTRY_UNKNOWN":
      if (p.spoof) return { at, kind: "alert", text: "Door: a photo or screen was held up - refused" };
      if (p.via === "body") return { at, kind: "unknown", text: "Someone walked in without showing a face (door camera)" };
      return { at, kind: "unknown", text: `Someone walked in, face not recognised (best match ${pct(p.score)})` };
    case "GATE_PERSON_OUT":
      return who
        ? { at, kind: "out", text: `${who} left the room${p.via === "body" ? " (recognised by body, face seen earlier)" : ""}` }
        : { at, kind: "out", text: "Someone left the room (not recognised)" };
    case "ROOM_SEEN":
      if (!who || p.via === "body") return null; // once-a-minute presence pings: too many to list
      if (p.via === "reentry_count") return { at, kind: "in", text: `${who} came back (door face + one more person in the room)` };
      if (p.via === "final_check") return { at, kind: "room", text: `${who} seen in the room in the final check` };
      return { at, kind: "room", text: `${who} recognised in the room` };
    case "ROOM_UNKNOWN_FACE":
      return { at, kind: "alert", text: "Unknown face sitting in the room (not enrolled in this class)" };
    default:
      return null;
  }
}

/**
 * The event log: the first room sighting per student is kept, later "recognised in the room" repeats are dropped
 * (the room camera re-reports every minute); everything else is kept, oldest first.
 */
export function eventLog(events: RawEvent[], name: (id: string) => string, alerts: LogLine[] = []): LogLine[] {
  const seenInRoom = new Set<string>();
  const lines: LogLine[] = [];
  const sorted = [...events].sort((a, b) => a.observed_at.localeCompare(b.observed_at));
  for (const e of sorted) {
    const wrong = wrongExitName(e, sorted);
    const line = wrong
      ? { at: e.observed_at, kind: "out" as const, text: `Someone left the room (the body was labelled ${name(wrong)}, but ${name(wrong)} was still in the room)` }
      : describeEvent(e, name);
    if (!line) continue;
    const sid = typeof e.payload?.student_id === "string" ? (e.payload.student_id as string) : null;
    if (e.event_type === "ROOM_SEEN" && !e.payload?.via && sid) {
      if (seenInRoom.has(sid)) continue;
      seenInRoom.add(sid);
    }
    if (e.event_type === "GATE_PERSON_OUT" && sid && !wrong) seenInRoom.delete(sid); // after leaving, the next sighting counts
    lines.push(line);
  }
  return [...lines, ...alerts].sort((a, b) => a.at.localeCompare(b.at));
}

const sidOf = (e: RawEvent) => (typeof e.payload?.student_id === "string" ? (e.payload.student_id as string) : null);
const ms = (e: RawEvent) => Date.parse(e.observed_at);

/**
 * A named exit whose name is proven wrong: that student's FACE is recognised in the room from 5 s before to 15 s after (a real return takes longer: 48-54 s in the demos)
 * the exit, with no door walk-in of theirs in between (demo 2026-12-05: jidan left on a body labelled Fahad; Fahad's
 * face was recognised in the room the same second). Returns the wrongly named student, else null.
 * Same rule as finalize_session (migration 20261205070000).
 */
export function wrongExitName(e: RawEvent, all: RawEvent[]): string | null {
  const sid = sidOf(e);
  if (e.event_type !== "GATE_PERSON_OUT" || !sid) return null;
  const t = ms(e);
  const seen = all.find((b) => b.event_type === "ROOM_SEEN" && sidOf(b) === sid && b.payload?.via !== "body"
    && b.payload?.via !== "reentry_count" && ms(b) >= t - 5000 && ms(b) <= t + 15000);
  if (!seen) return null;
  const cameBack = all.some((g) => g.event_type === "GATE_ENTRY_RECOGNISED" && sidOf(g) === sid && ms(g) >= t && ms(g) <= ms(seen));
  return cameBack ? null : sid;
}

export const FLAG_TEXT: Record<string, string> = {
  left_no_return: "left and did not come back",
  gate_out: "went out once",
  reentry: "came back in",
  unconfirmed: "door saw them, room camera never did",
  needs_review: "needs review",
  manual_check: "manual check",
  left_early: "left early",
};

export type Stay = { from: string; to: string };
const STAY_GAP_MS = 30_000; // seen every 5 s: more than 30 s without a sighting starts a new stay

/**
 * When each student was seen in the room: every room sighting (face, or a named body = same person, face hidden)
 * and every recognised walk-in at the door. Sightings closer than 30 s join one stay.
 */
export function presenceTimeline(events: RawEvent[]): Map<string, Stay[]> {
  const points = new Map<string, number[]>();
  for (const e of events) {
    const sid = sidOf(e);
    if (!sid || (e.event_type !== "ROOM_SEEN" && e.event_type !== "GATE_ENTRY_RECOGNISED")) continue;
    points.set(sid, [...(points.get(sid) ?? []), ms(e)]);
  }
  const out = new Map<string, Stay[]>();
  for (const [sid, ts] of points) {
    ts.sort((a, b) => a - b);
    const stays: { from: number; to: number }[] = [];
    for (const t of ts) {
      const last = stays[stays.length - 1];
      if (last && t - last.to <= STAY_GAP_MS) last.to = t;
      else stays.push({ from: t, to: t });
    }
    out.set(sid, stays.map((s) => ({ from: new Date(s.from).toISOString(), to: new Date(s.to).toISOString() })));
  }
  return out;
}
