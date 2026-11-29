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
