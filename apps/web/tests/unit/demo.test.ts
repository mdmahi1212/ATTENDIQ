import { describe, expect, it } from "vitest";
import { DEMO_LENGTHS, demoPolicy, describeDemo, formatPercentDuration, fullClassMinutes, withDemoPolicy } from "@/lib/demo";

describe("demo class timing", () => {
  it.each([...DEMO_LENGTHS, 6, 7, 8, 9, 11, 12, 13, 14])("uses the same percentage timing for a %i-minute class", () => {
    const p = demoPolicy();
    expect(p.present_until_pct).toBeLessThan(p.late_until_pct);
    expect(p.late_until_pct).toBeLessThan(100);
    expect(p.first_mismatch_check_pct).toBeLessThan(100 - p.recheck_before_end_pct);
    expect(p.verify_window_pct).toBeLessThan(100 - p.first_mismatch_check_pct);
    expect(p.door_marks_until_pct).toBe(17);
    expect(p.staff_count).toBe(0);
  });

  it("maps a six-minute video to the same class percentages as a 90-minute class", () => {
    expect(demoPolicy()).toMatchObject({
      present_until_pct: 11.11,
      late_until_pct: 33.33,
      door_marks_until_pct: 17,
      first_mismatch_check_pct: 11.11,
      mismatch_interval_pct: 5.56,
      recheck_before_end_pct: 5.56,
    });
    expect(describeDemo()).toContain("present until 11.11%");
    expect(formatPercentDuration(11.11, 90)).toBe("10 min");
    expect(formatPercentDuration(11.11, 6)).toBe("40 sec");
  });

  it("merges custom saved demo rules over defaults and falls back when invalid", () => {
    const custom = demoPolicy({ present_until_pct: 15, late_until_pct: 40, staff_count: 1, count_tolerance: 0 });
    expect(custom.present_until_pct).toBe(15);
    expect(custom.late_until_pct).toBe(40);
    expect(custom.staff_count).toBe(1);
    expect(custom.count_tolerance).toBe(0);
    expect(describeDemo(custom)).toContain("present until 15%");
    expect(demoPolicy({ present_until_pct: 50, late_until_pct: 20 })).toEqual(demoPolicy());
  });

  it("overrides demo policy keys without leaking staff_count and keeps the rest of the session policy", () => {
    const { staff_count: _ignored, ...expectedOverrides } = demoPolicy({ present_until_pct: 15, late_until_pct: 40 });
    void _ignored;
    const p = withDemoPolicy(
      { present_until_min: 10, appeal_days: 7, left_early_counts_as: "absent" },
      { present_until_pct: 15, late_until_pct: 40, staff_count: 2 },
    );
    expect(p).toMatchObject({ ...expectedOverrides, appeal_days: 7, left_early_counts_as: "absent" });
    expect(p).not.toHaveProperty("staff_count");
    const { staff_count: _s, ...defaultOverrides } = demoPolicy();
    void _s;
    expect(withDemoPolicy(null)).toEqual(defaultOverrides);
    expect(withDemoPolicy([1])).toEqual(defaultOverrides);
  });

  it("takes the full-class length from the timetable", () => {
    expect(fullClassMinutes([{ start_time: "09:00:00", end_time: "10:15:00" }, { start_time: "13:00", end_time: "13:50" }])).toBe(75);
    expect(fullClassMinutes([])).toBe(75);
    expect(fullClassMinutes([{ start_time: "09:00", end_time: "09:05" }])).toBe(75); // too short to be a class
  });
});
