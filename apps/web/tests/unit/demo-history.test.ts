import { describe, expect, it } from "vitest";
import { demoTally as tally } from "@/lib/demo";

describe("demo history tally", () => {
  it("counts final statuses and left-without-return", () => {
    expect(tally([
      { status: "present", flags: ["gate_out", "reentry"] },
      { status: "present", flags: [] },
      { status: "late", flags: null },
      { status: "absent", flags: ["left_no_return"] },
      { status: "left_early", flags: ["recheck_failed"] },
      { status: "absent", flags: [] },
      { status: "present", flags: ["unconfirmed"] },
    ])).toEqual({ present: 3, late: 1, absent: 3, left: 1 });
  });
});

describe("demo kind label", () => {
  it("reads policy.demo_kind and falls back for older demos", async () => {
    const { demoKind, DEMO_KIND_LABEL } = await import("@/lib/demo");
    expect(demoKind({ demo_kind: "live", present_until_min: 1 })).toBe("live");
    expect(demoKind({ demo_kind: "recorded" })).toBe("recorded");
    expect(demoKind({ present_until_min: 1 })).toBe("demo");
    expect(demoKind(null)).toBe("demo");
    expect(demoKind({ demo_kind: "hacked" })).toBe("demo");
    expect(DEMO_KIND_LABEL.live).toBe("Live phones");
  });
});
