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
  for (const e of [...events].sort((a, b) => a.observed_at.localeCompare(b.observed_at))) {
    const line = describeEvent(e, name);
    if (!line) continue;
    const sid = typeof e.payload?.student_id === "string" ? (e.payload.student_id as string) : null;
    if (e.event_type === "ROOM_SEEN" && !e.payload?.via && sid) {
      if (seenInRoom.has(sid)) continue;
      seenInRoom.add(sid);
    }
    if (e.event_type === "GATE_PERSON_OUT" && sid) seenInRoom.delete(sid); // after leaving, the next sighting counts
    lines.push(line);
  }
  return [...lines, ...alerts].sort((a, b) => a.at.localeCompare(b.at));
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
