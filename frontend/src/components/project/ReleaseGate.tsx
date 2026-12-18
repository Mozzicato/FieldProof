"use client";

import { Fragment, useState } from "react";
import { money, moneyShort } from "@/lib/api";
import { cx, Ref, Section } from "../ui";
import { useProject } from "./ctx";

const STATUS: Record<string, [string, string]> = {
  release: ["Release", "bg-verified text-white"],
  partial: ["Partial release", "bg-verified/15 text-verified"],
  hold: ["Hold", "bg-critical text-white"],
  settled: ["Settled", "bg-rule text-ink"],
  not_due: ["Not due", "bg-rule/60 text-mute"],
  not_scheduled: ["No schedule", "bg-rule/60 text-mute"],
};

export function GateChip({ s }: { s: string }) {
  const [label, tone] = STATUS[s] || [s, "bg-rule"];
  return <span className={cx("inline-block rounded-[2px] px-1.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide", tone)}>{label}</span>;
}

export default function ReleaseGate() {
  const { p, openRef } = useProject();
  const g = p.state.release_gate, cur = p.currency;
  const [open, setOpen] = useState<string | null>(null);
  if (!g) return null;
  const rows = g.milestones.filter((r: any) => r.status !== "not_scheduled");

  return (
    <Section title="Payment release gate" hint="For each milestone: should the next payment go out? Only verified work supports a payment. Click a row to see why.">
      <div className="card overflow-hidden" data-tour="gate">
        <div className="grid grid-cols-2 border-b border-rule md:grid-cols-4 md:divide-x md:divide-rule">
          <Stat label="Paid ahead of verified work" value={moneyShort(g.paid_ahead_of_verified, cur)} tone="text-critical"
            sub="paid for work nobody has verified" />
          <Stat label="Paid ahead of field observation" value={moneyShort(g.paid_ahead_of_observed, cur)} tone="text-high"
            sub="paid beyond what inspectors saw" />
          <Stat label="Safe to release now" value={moneyShort(g.recommended_release, cur)} tone="text-verified"
            sub="verified work not yet paid" />
          <Stat label="Claims on hold" value={moneyShort(g.held_claims, cur)} sub="claimed but not yet backed by evidence" />
        </div>
        <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-[13px]">
          <thead className="bg-paper text-left text-[11px] uppercase tracking-wide text-mute">
            <tr>
              <th className="px-4 py-2 font-medium">Milestone</th>
              <th className="px-2 py-2 font-medium">Decision</th>
              <th className="px-2 py-2 text-right font-medium">Claimed</th>
              <th className="px-2 py-2 text-right font-medium">Verified</th>
              <th className="px-2 py-2 text-right font-medium">Paid</th>
              <th className="px-4 py-2 text-right font-medium">Release now</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {rows.map((r: any) => (
              <Fragment key={r.milestone_id}>
                <tr onClick={() => setOpen(open === r.milestone_id ? null : r.milestone_id)}
                  className={cx("cursor-pointer hover:bg-paper", r.paid_ahead_of_verified > 0 && "bg-critical/[0.03]")}>
                  <td className="px-4 py-2"><span className="font-medium">{r.seq}. {r.name}</span>
                    {r.blockers.length > 0 && <span className="ml-2 text-[12px] text-high">{r.blockers.length} reason{r.blockers.length > 1 ? "s" : ""} to hold ▸</span>}</td>
                  <td className="px-2 py-2"><GateChip s={r.status} /></td>
                  <td className="px-2 py-2 text-right tabular-nums">{moneyShort(r.claimed_value, cur)}</td>
                  <td className="px-2 py-2 text-right tabular-nums text-verified">{moneyShort(r.verified_value, cur)}</td>
                  <td className={cx("px-2 py-2 text-right tabular-nums", r.paid_ahead_of_verified > 0 && "font-semibold text-critical")}>{moneyShort(r.paid, cur)}</td>
                  <td className="px-4 py-2 text-right font-semibold tabular-nums">{r.recommended_release ? money(r.recommended_release, cur) : "—"}</td>
                </tr>
                {open === r.milestone_id && (
                  <tr className="bg-paper">
                    <td colSpan={6} className="px-4 pb-3 pt-1 text-[12.5px]">
                      <p>{r.reason}</p>
                      {r.blockers.length > 0 && (
                        <ul className="mt-1.5 space-y-1">
                          {r.blockers.map((b: any, i: number) => (
                            <li key={i} className="flex items-center gap-2"><span className="text-high">●</span>{b.text} <Ref id={b.ref} onClick={openRef} /></li>
                          ))}
                        </ul>
                      )}
                      <p className="mt-1.5 text-mute">Observed value {money(r.observed_value, cur)} · scheduled {money(r.scheduled, cur)}</p>
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table></div>
        <p className="border-t border-rule px-4 py-2 text-[12px] text-mute">A recommendation for a person to approve. Paying above it needs a written reason, which is recorded.</p>
      </div>
    </Section>
  );
}

function Stat({ label, value, sub, tone }: { label: string; value: string; sub: string; tone?: string }) {
  return (
    <div className="px-4 py-3">
      <div className="kicker">{label}</div>
      <div className={cx("mt-1 font-serif text-[24px] font-semibold leading-none tabular-nums", tone)}>{value}</div>
      <div className="mt-1 text-[12.5px] text-ink-2">{sub}</div>
    </div>
  );
}
