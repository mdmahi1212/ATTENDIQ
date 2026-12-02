/** Demo classes apply the same class-progress percentages as a normal class. */
export const DEMO_LENGTHS = [5, 10, 15] as const;
export type DemoLength = (typeof DEMO_LENGTHS)[number];
export const FULL_CLASS_DEFAULT_MIN = 75;
export const TIMING_REFERENCE_MINUTES = 90;

export type DemoPolicy = {
  present_until_pct: number;
  late_until_pct: number;
  first_mismatch_check_pct: number;
  mismatch_interval_pct: number;
  verify_window_pct: number;
  recheck_window_pct: number;
  recheck_before_end_pct: number;
};

/** Class-relative timing defaults: these preserve 10/30/10/5-minute thresholds in a 90-minute class. */
export function demoPolicy(): DemoPolicy {
  return {
    present_until_pct: 11.11,
    late_until_pct: 33.33,
    first_mismatch_check_pct: 11.11,
    mismatch_interval_pct: 5.56,
    verify_window_pct: 5.56,
    recheck_window_pct: 4.44,
    recheck_before_end_pct: 5.56,
  };
}

/** How a demo class was started (stored as policy.demo_kind; older demos have none). */
export const DEMO_KINDS = ["recorded", "live", "website"] as const;
export type DemoKind = (typeof DEMO_KINDS)[number];

export const DEMO_KIND_LABEL: Record<DemoKind | "demo", string> = {
  recorded: "Recorded videos",
  live: "Live phones",
  website: "Started on the website",
  demo: "Demo (before labels)",
};

export function demoKind(policy: unknown): DemoKind | "demo" {
  const k = policy && typeof policy === "object" ? (policy as Record<string, unknown>).demo_kind : undefined;
  return typeof k === "string" && (DEMO_KINDS as readonly string[]).includes(k) ? (k as DemoKind) : "demo";
}

/** Merges the demo overrides over the session's policy (keeps every other key). */
export function withDemoPolicy(policy: unknown): Record<string, unknown> {
  const base = policy && typeof policy === "object" && !Array.isArray(policy) ? (policy as Record<string, unknown>) : {};
  return { ...base, ...demoPolicy() };
}

/** Length of a full class: the section's longest timetable slot ("HH:MM[:SS]" times), else 75 minutes. */
export function fullClassMinutes(slots: { start_time: string; end_time: string }[]): number {
  const min = (t: string) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3, 5));
  const lengths = slots.map((s) => min(s.end_time) - min(s.start_time)).filter((n) => n >= 10 && n <= 240);
  return lengths.length ? Math.max(...lengths) : FULL_CLASS_DEFAULT_MIN;
}

/** One-line summary of a demo timing for buttons and confirmations. */
export function describeDemo(): string {
  const p = demoPolicy();
  return `present until ${p.present_until_pct}% and late until ${p.late_until_pct}% of class; final count check in the last ${p.recheck_before_end_pct}%`;
}

type TallyRow = { status: string; flags: string[] | null };

/** Counts for one finished demo class: who ended present / late / absent, and how many left without coming back. */
export function demoTally(rows: TallyRow[]) {
  const n = (s: string) => rows.filter((r) => r.status === s).length;
  return {
    present: n("present"),
    late: n("late"),
    absent: n("absent") + n("left_early"),
    left: rows.filter((r) => r.flags?.includes("left_no_return")).length,
  };
}
