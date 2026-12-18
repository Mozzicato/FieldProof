"use client";

import Link from "next/link";
import { BAND_TONE, ConfirmedBar, useContractors } from "@/components/ContractorRecord";
import { cx, Empty } from "@/components/ui";
import { moneyShort, pct } from "@/lib/api";

export default function Contractors() {
  const data = useContractors(true);
  return (
    <div className="mx-auto max-w-[1180px] px-4 py-6 md:px-8 md:py-8">
      <div className="kicker">Choosing who to contract</div>
      <h1 className="font-serif text-[26px] font-semibold md:text-[30px]">Contractor track records</h1>
      <p className="mt-1 max-w-[760px] text-mute">
        How much of the work each contractor claimed was also seen by an independent field inspection, weighted by the
        milestone payments. Built automatically from every project FieldProof monitors, so the record follows the firm to its next contract.
      </p>
      {!data ? <div className="mt-6 text-mute">Loading…</div> : !data.contractors.length ? <div className="mt-6"><Empty>No contractors on your projects yet.</Empty></div> : (
        <div className="mt-6 space-y-4">
          {data.contractors.map((c) => (
            <div key={c.org_id} className="card p-4 md:p-5">
              <div className="grid grid-cols-1 gap-4 md:grid-cols-[1.2fr_1fr]">
                <div>
                  <div className="font-serif text-[19px] font-semibold">{c.name}</div>
                  <div className={cx("text-[13px] font-medium", BAND_TONE[c.band])}>{c.band_label}</div>
                  <div className="mt-3 flex items-baseline gap-3">
                    <span className={cx("font-serif text-[30px] font-semibold leading-none tabular-nums", BAND_TONE[c.band])}>{pct(c.confirmed_pct)}</span>
                    <span className="text-[12.5px] text-mute">of claimed work confirmed ({moneyShort(c.confirmed_value)} of {moneyShort(c.claimed_value)})</span>
                  </div>
                  <div className="mt-2 max-w-[420px]"><ConfirmedBar c={c} /></div>
                </div>
                <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-[13px] md:grid-cols-2">
                  <div><dt className="text-[11.5px] text-mute">Projects</dt><dd className="font-semibold">{c.projects.length} · {moneyShort(c.contract_value)}</dd></div>
                  <div><dt className="text-[11.5px] text-mute">Inspected milestones</dt><dd className="font-semibold">{c.inspected_milestones}</dd></div>
                  <div><dt className="text-[11.5px] text-mute">High/critical discrepancies open</dt><dd className={cx("font-semibold", c.serious_open ? "text-high" : "text-verified")}>{c.serious_open}</dd></div>
                  <div><dt className="text-[11.5px] text-mute">Paid ahead of verified work</dt><dd className={cx("font-semibold", c.paid_ahead_of_verified > 0 ? "text-high" : "")}>{moneyShort(c.paid_ahead_of_verified)}</dd></div>
                </dl>
              </div>
              <div className="mt-4 overflow-x-auto border-t border-rule pt-3">
                <table className="w-full min-w-[560px] text-[13px]">
                  <thead><tr className="text-left text-[11.5px] text-mute"><th className="pb-1 font-normal">Project</th><th className="font-normal">Claimed</th><th className="font-normal">Confirmed</th><th className="font-normal">Inspected</th><th className="font-normal">Serious open</th></tr></thead>
                  <tbody>
                    {c.projects.map((x) => (
                      <tr key={x.id} className="border-t border-rule-2">
                        <td className="py-1.5 pr-3"><Link href={`/projects/${x.id}`} className="hover:underline"><span className="id text-mute">{x.ref}</span> {x.name}</Link></td>
                        <td className="tabular-nums">{moneyShort(x.claimed_value)}</td>
                        <td className="tabular-nums">{pct(x.confirmed_pct)}</td>
                        <td className="tabular-nums">{x.inspected_milestones}</td>
                        <td className={cx("tabular-nums", x.serious_open > 0 && "text-high")}>{x.serious_open}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
          <p className="text-[12px] text-mute">{data.method}</p>
        </div>
      )}
    </div>
  );
}
