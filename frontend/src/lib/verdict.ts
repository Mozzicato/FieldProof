/** One plain-language call per project, so anyone can tell at a glance what the evidence says about paying. */
export type Tone = "stop" | "check" | "go";

export interface VerdictInput {
  paidAhead: number;      // disbursed minus value of human-verified work
  holds: number;          // milestone payments the gate holds
  release: number;        // verified, unpaid work that can be released now
  serious: number;        // open critical/high discrepancies
  stale: number;          // milestones relying on a stale inspection
  contract: number;       // adjusted contract value
}

export function verdict(v: VerdictInput): { tone: Tone; label: string } {
  const material = v.paidAhead > Math.max(1, 0.02 * (v.contract || 0));
  if (material && (v.holds > 0 || v.serious > 0)) return { tone: "stop", label: "Hold further payment" };
  if (v.holds > 0 || v.serious > 0 || v.stale > 0 || material) return { tone: "check", label: "Check before paying" };
  if (v.release > 0) return { tone: "go", label: "Ready to release" };
  return { tone: "go", label: "Evidence supports payments" };
}

export const TONE: Record<Tone, { chip: string; band: string; bar: string; text: string }> = {
  stop: { chip: "bg-critical text-white", band: "bg-critical/[0.05] border-critical/30", bar: "bg-critical", text: "text-critical" },
  check: { chip: "bg-medium text-white", band: "bg-medium/[0.06] border-medium/30", bar: "bg-medium", text: "text-medium" },
  go: { chip: "bg-verified text-white", band: "bg-verified/[0.06] border-verified/30", bar: "bg-verified", text: "text-verified" },
};
