/** The verdict is computed on the server (analysis.verdict_of), so every screen and every alert agree. */
export type Tone = "stop" | "check" | "go";
export type Verdict = { tone: Tone; label: string; paid_ahead_of_verified: number; holds: number; serious: number; stale: number; recommended_release: number };

export const TONE: Record<Tone, { chip: string; band: string; bar: string; text: string }> = {
  stop: { chip: "bg-critical text-white", band: "bg-critical/[0.05] border-critical/30", bar: "bg-critical", text: "text-critical" },
  check: { chip: "bg-medium text-white", band: "bg-medium/[0.06] border-medium/30", bar: "bg-medium", text: "text-medium" },
  go: { chip: "bg-verified text-white", band: "bg-verified/[0.06] border-verified/30", bar: "bg-verified", text: "text-verified" },
};
