"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, moneyShort, pct } from "@/lib/api";
import { cx, Section } from "./ui";

export type Contractor = {
  org_id: string; name: string; confirmed_pct: number | null; band: "strong" | "mixed" | "weak" | "insufficient"; band_label: string;
  claimed_value: number; confirmed_value: number; inspected_milestones: number; serious_open: number; paid_ahead_of_verified: number;
  contract_value: number;
  projects: { id: string; ref: string; name: string; confirmed_pct: number | null; claimed_value: number; confirmed_value: number;
              inspected_milestones: number; serious_open: number; paid_ahead_of_verified: number }[];
};

let cache: Promise<{ contractors: Contractor[]; method: string }> | null = null;
export function useContractors(fresh = false) {
  const [data, setData] = useState<{ contractors: Contractor[]; method: string } | null>(null);
  useEffect(() => {
    if (fresh || !cache) cache = api("/api/contractors");
    cache.then(setData).catch(() => { cache = null; });
  }, [fresh]);
  return data;
}

export const BAND_TONE: Record<string, string> = {
  strong: "text-verified", mixed: "text-medium", weak: "text-high", insufficient: "text-mute",
};
const BAR: Record<string, string> = { strong: "bg-verified", mixed: "bg-medium", weak: "bg-high", insufficient: "bg-rule" };

export function ConfirmedBar({ c }: { c: Pick<Contractor, "confirmed_pct" | "band"> }) {
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-rule-2" role="img" aria-label={`${pct(c.confirmed_pct)} of claimed value confirmed`}>
      <div className={cx("h-full rounded-full", BAR[c.band])} style={{ width: `${c.confirmed_pct ?? 0}%` }} />
    </div>
  );
}

/** Compact card for a project's own contractor. */
export function ContractorCard({ orgId, projectId }: { orgId: string; projectId?: string }) {
  const data = useContractors();
  const c = data?.contractors.find((x) => x.org_id === orgId);
  if (!c) return null;
  const others = c.projects.filter((x) => x.id !== projectId);
  return (
    <Section title="Contractor track record" kicker={c.name} action={<Link href="/contractors" className="text-[12.5px] underline">All contractors</Link>}>
      <div className="card p-4">
        <div className="flex items-baseline gap-3">
          <span className={cx("font-serif text-[26px] font-semibold leading-none tabular-nums", BAND_TONE[c.band])}>{pct(c.confirmed_pct)}</span>
          <span className="text-[12.5px] text-mute">of claimed work confirmed by independent inspection</span>
        </div>
        <div className="mt-2"><ConfirmedBar c={c} /></div>
        <div className={cx("mt-2 text-[13px] font-medium", BAND_TONE[c.band])}>{c.band_label}</div>
        <div className="mt-1 text-[12px] text-mute">
          {moneyShort(c.confirmed_value)} of {moneyShort(c.claimed_value)} claimed · {c.inspected_milestones} inspected milestones across {c.projects.length} project{c.projects.length === 1 ? "" : "s"}
          {c.serious_open > 0 && <> · <span className="text-high">{c.serious_open} high/critical open</span></>}
        </div>
        {others.length > 0 && (
          <div className="mt-3 space-y-1 border-t border-rule pt-2 text-[12px]">
            {others.map((x) => (
              <Link key={x.id} href={`/projects/${x.id}`} className="flex justify-between gap-3 hover:underline">
                <span className="truncate">{x.ref} · {x.name}</span><span className="shrink-0 tabular-nums">{pct(x.confirmed_pct)}</span>
              </Link>
            ))}
          </div>
        )}
      </div>
    </Section>
  );
}

/** One line, for choosing a contractor when setting up a project. */
export function ContractorHint({ orgId }: { orgId: string }) {
  const data = useContractors();
  if (!orgId || !data) return null;
  const c = data.contractors.find((x) => x.org_id === orgId);
  if (!c) return <span className="mt-1 block text-[11.5px] text-mute">No track record on projects your organisation can see.</span>;
  return (
    <span className={cx("mt-1 block text-[11.5px]", BAND_TONE[c.band])}>
      Track record: {pct(c.confirmed_pct)} of claimed work confirmed on inspection ({c.inspected_milestones} inspected milestones, {c.projects.length} project{c.projects.length === 1 ? "" : "s"}) · {c.band_label}
    </span>
  );
}
