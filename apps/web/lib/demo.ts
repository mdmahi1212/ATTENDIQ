import { demoPolicySchema, type DemoPolicy } from "@/lib/validation";

/** Demo classes default to the standard class-progress percentages and can be customized in Admin -> Settings. */
export const DEMO_LENGTHS = [5, 10, 15] as const;
export type DemoLength = (typeof DEMO_LENGTHS)[number];
export const FULL_CLASS_DEFAULT_MIN = 75;
export const TIMING_REFERENCE_MINUTES = 90;

export type { DemoPolicy };

export const DEFAULT_DEMO_POLICY: DemoPolicy = {
  present_until_pct: 11.11,
  late_until_pct: 33.33,
  door_marks_until_pct: 17,
  first_mismatch_check_pct: 11.11,
  mismatch_interval_pct: 5.56,
  verify_window_pct: 5.56,
  recheck_before_end_pct: 5.56,
  recheck_window_pct: 4.44,
  staff_count: 0,
  count_tolerance: 1,
  verify_threshold: 0.5,
  gps_max_accuracy_m: 40,
  qr_slot_seconds: 20,
};

/** Returns the effective demo class policy (saved overrides merged over defaults). */
export function demoPolicy(saved?: unknown): DemoPolicy {
  const raw = saved && typeof saved === "object" && !Array.isArray(saved) ? (saved as Record<string, unknown>) : {};
  const parsed = demoPolicySchema.safeParse({ ...DEFAULT_DEMO_POLICY, ...raw });
  return parsed.success ? parsed.data : DEFAULT_DEMO_POLICY;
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

/** Merges the demo policy overrides over the session's policy (keeps every other key; excludes staff_count column). */
export function withDemoPolicy(policy: unknown, savedDemo?: unknown): Record<string, unknown> {
  const base = policy && typeof policy === "object" && !Array.isArray(policy) ? (policy as Record<string, unknown>) : {};
  const { staff_count: _staffCount, ...overrides } = demoPolicy(savedDemo);
  void _staffCount;
  return { ...base, ...overrides };
}

/** Length of a full class: the section's longest timetable slot ("HH:MM[:SS]" times), else 75 minutes. */
export function fullClassMinutes(slots: { start_time: string; end_time: string }[]): number {
  const min = (t: string) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3, 5));
  const lengths = slots.map((s) => min(s.end_time) - min(s.start_time)).filter((n) => n >= 10 && n <= 240);
  return lengths.length ? Math.max(...lengths) : FULL_CLASS_DEFAULT_MIN;
}

/** One-line summary of demo timing for buttons and confirmations. */
export function describeDemo(savedDemo?: unknown): string {
  const p = demoPolicy(savedDemo);
  return `present until ${p.present_until_pct}% and late until ${p.late_until_pct}% of class; final count check in the last ${p.recheck_before_end_pct}%`;
}

/** Formats a percentage of a given class length in minutes as a human-readable duration (e.g. "40 sec" or "10 min"). */
export function formatPercentDuration(percent: number, totalMinutes: number): string {
  const totalSeconds = Math.round((totalMinutes * 60 * percent) / 100);
  if (totalSeconds < 60) return `${totalSeconds} sec`;
  const mins = Math.round((totalSeconds / 60) * 10) / 10;
  return `${Number.isInteger(mins) ? mins : mins.toFixed(1)} min`;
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
