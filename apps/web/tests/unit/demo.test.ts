import { describe, expect, it } from "vitest";
import { DEMO_LENGTHS, demoPolicy, describeDemo, fullClassMinutes, withDemoPolicy } from "@/lib/demo";

describe("demo class timing", () => {
  it.each([...DEMO_LENGTHS, 6, 7, 8, 9, 11, 12, 13, 14])("uses the same percentage timing for a %i-minute class", (m) => {
    const p = demoPolicy(m);
    expect(p.present_until_pct).toBeLessThan(p.late_until_pct);
    expect(p.late_until_pct).toBeLessThan(100);
    expect(p.first_mismatch_check_pct).toBeLessThan(100 - p.recheck_before_end_pct);
    expect(p.verify_window_pct).toBeLessThan(100 - p.first_mismatch_check_pct);
    expect(Object.values(p).every((v) => v > 0 && v < 100)).toBe(true);
  });

  it("maps a six-minute video to the same class percentages as a 90-minute class", () => {
    expect(demoPolicy(6)).toMatchObject({
      present_until_pct: 11.11,
      late_until_pct: 33.33,
      first_mismatch_check_pct: 11.11,
      mismatch_interval_pct: 5.56,
      recheck_before_end_pct: 5.56,
    });
    expect(describeDemo(6)).toContain("present until 11.11%");
  });

  it("overrides only the timing keys and keeps the rest of the session policy", () => {
    const p = withDemoPolicy({ present_until_min: 10, appeal_days: 7, left_early_counts_as: "absent" }, 5);
    expect(p).toMatchObject({ ...demoPolicy(5), appeal_days: 7, left_early_counts_as: "absent" });
    expect(withDemoPolicy(null, 10)).toEqual({ ...demoPolicy(10) });
    expect(withDemoPolicy([1], 10)).toEqual({ ...demoPolicy(10) });
  });

  it("takes the full-class length from the timetable", () => {
    expect(fullClassMinutes([{ start_time: "09:00:00", end_time: "10:15:00" }, { start_time: "13:00", end_time: "13:50" }])).toBe(75);
    expect(fullClassMinutes([])).toBe(75);
    expect(fullClassMinutes([{ start_time: "09:00", end_time: "09:05" }])).toBe(75); // too short to be a class
  });
});
