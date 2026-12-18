"use client";

import { pct } from "@/lib/api";
import { cx } from "./ui";

/** Claim vs reality: reported (hatched), independently observed, human-verified, and payment released. */
export function Ledger({ reported, observed, verified, paid, compact, labels, paidLabel }: {
  reported: number; observed: number | null; verified: number | null; paid?: number | null; compact?: boolean; labels?: [string, string, string]; paidLabel?: string;
}) {
  const rows: [string, number | null, string, string][] = [
    [labels?.[0] || "Contractor says", reported, "hatch", "text-claim"],
    [labels?.[1] || "Inspector saw", observed, "bg-observed", "text-observed"],
    [labels?.[2] || "Verified", verified, "bg-verified", "text-verified"],
  ];
  return (
    <div className={cx("relative", compact ? "space-y-[3px]" : "space-y-1.5")}>
      {rows.map(([label, v, fill, tone]) => (
        <div key={label} className="flex items-center gap-2">
          {!compact && <span className={cx("w-[104px] shrink-0 text-[12.5px] font-medium", tone)}>{label}</span>}
          <div className={cx("relative flex-1 overflow-hidden rounded-[1px] bg-rule-2", compact ? "h-[6px]" : "h-[11px]")}>
            {v != null && <div className={cx("absolute inset-y-0 left-0", fill)} style={{ width: `${Math.min(100, v)}%` }} />}
          </div>
          <span className={cx("shrink-0 text-right tabular-nums", compact ? "w-8 text-[11px]" : "w-10 text-[12px] font-medium", tone)}>
            {v == null ? "—" : pct(v)}
          </span>
        </div>
      ))}
      {paid != null && (
        <div className={cx("pointer-events-none absolute top-[-3px] bottom-[-3px]", compact ? "left-0 right-10" : "left-[112px] right-12")}>
          <div className="absolute inset-y-0 border-l-2 border-dashed border-ink" style={{ left: `${Math.min(100, paid)}%` }}>
            {!compact && <span className="absolute -top-4 -translate-x-1/2 whitespace-nowrap bg-ink px-1 text-[10.5px] font-semibold text-paper">{paidLabel || "PAID"} {pct(paid)}</span>}
          </div>
        </div>
      )}
    </div>
  );
}

export function LedgerKey() {
  return (
    <div className="flex flex-wrap items-center gap-4 text-[12.5px] text-ink-2">
      <span className="flex items-center gap-1.5"><span className="hatch inline-block h-2.5 w-5" />Contractor says (claim)</span>
      <span className="flex items-center gap-1.5"><span className="inline-block h-2.5 w-5 bg-observed" />Independent inspector saw</span>
      <span className="flex items-center gap-1.5"><span className="inline-block h-2.5 w-5 bg-verified" />Verified by a reviewer</span>
      <span className="flex items-center gap-1.5"><span className="inline-block h-3 w-0 border-l-2 border-dashed border-ink" />Paid so far</span>
    </div>
  );
}
