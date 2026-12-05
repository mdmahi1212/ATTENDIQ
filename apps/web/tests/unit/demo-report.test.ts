import { describe, expect, it } from "vitest";
import { describeEvent, eventLog, presenceTimeline, type RawEvent } from "@/lib/demo-report";

const names: Record<string, string> = { a: "Tanim", b: "jidan" };
const name = (id: string) => names[id] ?? "?";
const ev = (event_type: string, observed_at: string, payload: Record<string, unknown> = {}): RawEvent => ({ event_type, observed_at, payload });

describe("demo class event log", () => {
  it("describes door, room and leaving events in plain words", () => {
    expect(describeEvent(ev("GATE_ENTRY_RECOGNISED", "t", { student_id: "a", score: 0.81 }), name)?.text).toBe("Tanim walked in (door camera, match 0.81)");
    expect(describeEvent(ev("GATE_PERSON_OUT", "t", { student_id: "b", via: "body" }), name)?.text).toContain("jidan left the room");
    expect(describeEvent(ev("GATE_PERSON_OUT", "t", {}), name)?.text).toBe("Someone left the room (not recognised)");
    expect(describeEvent(ev("ROOM_SEEN", "t", { student_id: "b", via: "reentry_count" }), name)?.text).toContain("jidan came back");
    expect(describeEvent(ev("EDGE_HEARTBEAT", "t"), name)).toBeNull();
    expect(describeEvent(ev("ROOM_SEEN", "t", { student_id: "a", via: "body" }), name)).toBeNull();
  });

  it("keeps the first room sighting per stay, drops minute repeats, merges alerts in time order", () => {
    const log = eventLog(
      [
        ev("ROOM_SEEN", "2026-11-29T23:11:00Z", { student_id: "a" }),
        ev("GATE_ENTRY_RECOGNISED", "2026-11-29T23:10:00Z", { student_id: "a", score: 0.7 }),
        ev("ROOM_SEEN", "2026-11-29T23:12:00Z", { student_id: "a" }),
        ev("GATE_PERSON_OUT", "2026-11-29T23:13:00Z", { student_id: "a" }),
        ev("ROOM_SEEN", "2026-11-29T23:15:00Z", { student_id: "a" }),
      ],
      name,
      [{ at: "2026-11-29T23:14:00Z", kind: "alert", text: "Count does not match" }],
    );
    expect(log.map((l) => l.text)).toEqual([
      "Tanim walked in (door camera, match 0.70)",
      "Tanim recognised in the room",
      "Tanim left the room",
      "Count does not match",
      "Tanim recognised in the room",
    ]);
  });

  it("an exit whose name is proven wrong (that face is seen in the room right after) is shown as someone else", () => {
    const log = eventLog(
      [
        ev("GATE_PERSON_OUT", "2026-12-05T06:33:28Z", { student_id: "a", via: "body" }),
        ev("ROOM_SEEN", "2026-12-05T06:33:28Z", { student_id: "a" }),
      ],
      name,
    );
    expect(log.map((l) => l.text)).toEqual([
      "Someone left the room (the body was labelled Tanim, but Tanim was still in the room)",
      "Tanim recognised in the room",
    ]);
  });
});

describe("presence timeline", () => {
  it("joins sightings closer than 30 s and starts a new stay after a gap", () => {
    const at = (s: number) => new Date(Date.UTC(2026, 11, 5, 1, 0, s)).toISOString();
    const t = presenceTimeline([
      ev("GATE_ENTRY_RECOGNISED", at(0), { student_id: "a" }),
      ev("ROOM_SEEN", at(10), { student_id: "a" }),
      ev("ROOM_SEEN", at(15), { student_id: "a", via: "body" }),
      ev("ROOM_SEEN", at(55), { student_id: "a" }), // 40 s gap: went out and came back
      ev("GATE_PERSON_OUT", at(20), { student_id: "a" }),
    ]);
    expect(t.get("a")).toEqual([{ from: at(0), to: at(15) }, { from: at(55), to: at(55) }]);
  });
});
