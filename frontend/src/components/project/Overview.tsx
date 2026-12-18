"use client";

import { useEffect, useState } from "react";
import { api, human, money, moneyShort, pct } from "@/lib/api";
import { ContractorCard } from "../ContractorRecord";
import { Ledger, LedgerKey } from "../Ledger";
import SiteMap from "../SiteMap";
import ReleaseGate from "./ReleaseGate";
import Timeline from "./Timeline";
import { TONE, Verdict } from "@/lib/verdict";
import { Collapse, cx, Info, Ref, Section, Severity } from "../ui";
import { useProject } from "./ctx";

function scrollTo(tour: string) {
  document.querySelector(`[data-tour=${tour}]`)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

export default function Overview({ goTab }: { goTab: (t: string) => void }) {
  const { p, evidence, disc, openRef } = useProject();
  const [fc, setFc] = useState<any>(null);
  useEffect(() => { api(`/api/projects/${p.id}/timeline`).then((t) => setFc(t.forecast)).catch(() => {}); }, [p.id, p.state]);
  const st = p.state, pr = st.progress, fn = st.finance, me = st.measures, cur = p.currency;
  const gap = pr.reported_pct - pr.observed_pct;
  const open = disc.filter((x) => !["resolved", "dismissed"].includes(x.status));
  const pins = evidence.filter((e) => e.lat != null).map((e) => ({
    lat: e.lat, lng: e.lng, id: e.id,
    color: e.kind === "contractor_report" ? "#c2620a" : e.kind === "field_inspection" ? "#2c5d84" : "#2f6b4f",
    label: `${e.id} · ${human(e.kind)} · ${e.distance_from_site_m != null ? Math.round(e.distance_from_site_m) + " m from site" : ""}`,
  }));

  const g = st.release_gate;
  const held = (g?.milestones || []).filter((r: any) => r.status === "hold");
  const serious = open.filter((x) => ["critical", "high"].includes(x.severity)).length;
  const stale = me.observation_freshness.stale_milestones || 0;
  const v: Verdict = st.verdict;
  const awaiting = v.label === "Awaiting first inspection";
  const t = TONE[v.tone];
  const steps: [string, () => void][] = [];
  if (awaiting) steps.push(["Send an independent inspector for a first visit, with photos, GPS and a milestone-by-milestone check", () => goTab("evidence")]);
  if (p.data_source === "public_record") steps.push([`Read the ${p.sources.length} published source${p.sources.length === 1 ? "" : "s"} below and record what they claim`, () => scrollTo("sources")]);
  if (g?.recommended_release > 0) steps.push([`Release ${moneyShort(g.recommended_release, cur)} for work that is verified and unpaid`, () => scrollTo("gate")]);
  if (held.length) steps.push([`Send an independent inspector to check "${held[0].name}"${held.length > 1 ? ` and ${held.length - 1} more milestone${held.length > 2 ? "s" : ""}` : ""}`, () => scrollTo("gate")]);
  if (serious) steps.push([`Review ${serious} serious discrepanc${serious > 1 ? "ies" : "y"} the rules found`, () => goTab("discrepancies")]);
  if (stale) steps.push([`Re-inspect: ${stale} milestone${stale > 1 ? "s rely" : " relies"} on an inspection older than ${me.observation_freshness.stale_after_days} days`, () => scrollTo("gate")]);
  if (!steps.length && st.outstanding_evidence.length) steps.push([`Collect ${st.outstanding_evidence.length} missing evidence item${st.outstanding_evidence.length > 1 ? "s" : ""}`, () => goTab("evidence")]);

  return (
    <div>
      {/* The verdict: what the evidence says about paying, in one look */}
      <div className={cx("mb-7 overflow-hidden rounded-[4px] border", t.band)} data-tour="position">
        <div className="grid grid-cols-1 lg:grid-cols-[1.3fr_1fr]">
          <div className="relative p-5 pl-6 md:p-6 md:pl-7">
            <span className={cx("absolute inset-y-0 left-0 w-1.5", t.bar)} />
            <span className={cx("inline-block rounded-[2px] px-2 py-0.5 text-[12px] font-bold uppercase tracking-wider", t.chip)}>{v.label}</span>
            <p className="mt-3 font-serif text-[21px] leading-snug md:text-[25px]">
              {awaiting ? (
                <>Nobody independent has inspected this project yet, so nothing about it is verified.</>
              ) : (g?.paid_ahead_of_verified || 0) > 0 ? (
                <><b className={t.text}>{moneyShort(g.paid_ahead_of_verified, cur)}</b> has been paid for work nobody independent has confirmed.</>
              ) : gap > 0 ? (
                <>Payments are covered by verified work, but the contractor&apos;s claim of {pct(pr.reported_pct)} is ahead of what inspectors saw.</>
              ) : (
                <>What the contractor reports matches what inspectors saw, and payments are covered by verified work.</>
              )}
            </p>
            <div className="mt-5 max-w-[620px]"><Ledger reported={pr.reported_pct} observed={pr.observed_pct} verified={pr.verified_pct} paid={fn.disbursed_pct_of_contract} /></div>
          </div>
          <div className="border-t border-rule/70 bg-sheet/70 p-5 md:p-6 lg:border-l lg:border-t-0">
            <div className="kicker">What to do next</div>
            {steps.length ? (
              <ol className="mt-2.5 space-y-2">
                {steps.slice(0, 3).map(([label, go], i) => (
                  <li key={i}>
                    <button onClick={go} className="group flex w-full items-start gap-2.5 text-left text-[14px] leading-snug">
                      <span className={cx("mt-px flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold text-white", t.bar)}>{i + 1}</span>
                      <span className="group-hover:underline">{label}</span>
                    </button>
                  </li>
                ))}
              </ol>
            ) : <p className="mt-2.5 text-[14px] text-verified">Nothing needs attention right now.</p>}
            <div className="mt-5 grid grid-cols-2 gap-x-4 gap-y-3 border-t border-rule/70 pt-4">
              <Measure label="Evidence in" value={me.evidence_completeness.pct == null ? "—" : pct(me.evidence_completeness.pct)}
                sub={`${me.evidence_completeness.satisfied}/${me.evidence_completeness.required} required items`} note={me.evidence_completeness.explanation} />
              <Measure label="Open issues" value={String(me.evidence_consistency.open_discrepancies)} tone={me.evidence_consistency.open_discrepancies ? "text-high" : "text-verified"}
                sub={serious ? `${serious} serious` : "none serious"} note={me.evidence_consistency.explanation} />
              <Measure label="Inspection freshness" value={me.observation_freshness.mean_confidence_pct == null ? "—" : pct(me.observation_freshness.mean_confidence_pct)}
                tone={stale ? "text-high" : me.observation_freshness.mean_confidence_pct != null && me.observation_freshness.mean_confidence_pct < 60 ? "text-medium" : "text-observed"}
                sub={me.observation_freshness.oldest_age_days == null ? "nothing relies on one" : `last visit ${me.observation_freshness.oldest_age_days} days ago`}
                note={me.observation_freshness.explanation} />
              <Measure label="Likely finish" value={fc ? new Date(fc.projected_completion).toLocaleDateString("en-GB", { month: "short", year: "numeric" }) : "—"}
                tone={fc && fc.days_late > 0 ? "text-critical" : "text-verified"}
                sub={!fc ? "needs an inspection" : fc.days_late > 0 ? `${fc.days_late} days late` : "on schedule"}
                note="Forecast from the pace independent inspectors observed, never from the contractor's claims." />
            </div>
          </div>
        </div>
      </div>

      {p.data_source === "public_record" && (
        <Section tour="sources" title="Published sources" hint="This is a real project. Everything below comes from published reports, each linked. FieldProof has not inspected it; the next step is an independent visit.">
          <ol className="card divide-y divide-rule">
            {(p.sources || []).map((src: any, i: number) => (
              <li key={i} className="grid gap-1 px-4 py-3 sm:grid-cols-[110px_1fr] sm:gap-4">
                <div className="text-[12.5px] font-semibold text-ink-2">{src.date}</div>
                <div>
                  <div className="text-[14px]">{src.finding}</div>
                  <a href={src.url} target="_blank" rel="noreferrer" className="mt-0.5 block text-[12.5px] text-observed underline">{src.publisher}: {src.title}</a>
                </div>
              </li>
            ))}
          </ol>
          <p className="mt-2 text-[12px] text-mute">Published reports can disagree or go out of date. They are leads for an inspection, not verified evidence.</p>
        </Section>
      )}

      {p.data_source !== "public_record" && <ReleaseGate />}
      <Timeline />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1.35fr_1fr]">
        <div>
          <Section title="Milestones" hint="Each stage of the work: what the contractor says, what inspectors saw, and what was paid. Click one for its records." action={<button className="text-[12.5px] underline" onClick={() => goTab("milestones")}>Manage</button>}>
            <div className="card divide-y divide-rule">
              {st.milestones.map((m: any) => {
                const paidPct = m.payment_amount ? (100 * m.paid_amount) / m.payment_amount : null;
                return (
                  <button key={m.id} onClick={() => openRef(m.id)} className="grid w-full items-center gap-2 px-4 py-3 text-left hover:bg-paper sm:grid-cols-[180px_1fr] sm:gap-4">
                    <div>
                      <div className="text-[13px] font-semibold leading-tight">{m.seq}. {m.name}</div>
                      <div className="mt-0.5 text-[12px] text-mute">paid {moneyShort(m.paid_amount, cur)} of {moneyShort(m.payment_amount, cur)}</div>
                      {m.outstanding_evidence.length > 0 && m.reported_pct > 0 && <div className="mt-0.5 text-[12px] text-high">{m.outstanding_evidence.length} evidence item{m.outstanding_evidence.length > 1 ? "s" : ""} missing</div>}
                      {m.observed_stale && <div className="mt-0.5 text-[12px] text-high">inspection {m.observed_age_days} days old: re-inspect</div>}
                    </div>
                    <Ledger compact reported={m.reported_pct} observed={m.observed_pct} verified={m.verified_pct} paid={paidPct} />
                  </button>
                );
              })}
            </div>
            <div className="mt-2"><LedgerKey /></div>
          </Section>

          <Collapse title="Money in detail" summary={<>paid {moneyShort(fn.disbursed, cur)} of {moneyShort(fn.adjusted_contract_value, cur)}</>}>
            <div className="divide-y divide-rule text-[13px]">
              {[
                ["Approved budget", money(p.approved_budget, cur), ""],
                ["Contract value", money(p.contract_value, cur), `budget − contract = ${money(fn.budget_minus_contract, cur)}`],
                ["Approved variations", money(fn.approved_variations, cur), `adjusted contract ${money(fn.adjusted_contract_value, cur)}`],
                ["Recorded disbursements", money(fn.disbursed, cur), `${pct(fn.disbursed_pct_of_contract)} of adjusted contract`],
                ["Scheduled value of reported work", money(fn.schedule_value_reported, cur), "milestone payments × reported %"],
                ["Scheduled value of observed work", money(fn.schedule_value_observed, cur), "milestone payments × observed %"],
                ["Scheduled value of verified work", money(fn.schedule_value_verified, cur), "milestone payments × verified %"],
                ["Paid beyond verified value", money(fn.paid_minus_verified_value, cur), "disbursed − verified scheduled value"],
              ].map(([k, v, n], i) => (
                <div key={k} className={cx("grid grid-cols-[1fr_auto] gap-3 px-4 py-2 md:gap-4", i === 7 && fn.paid_minus_verified_value > 0 && "bg-high/5")}>
                  <div>{k}<div className="text-[11.5px] text-mute">{n}</div></div>
                  <div className={cx("self-center font-semibold tabular-nums", i === 7 && fn.paid_minus_verified_value > 0 && "text-high")}>{v}</div>
                </div>
              ))}
              {fn.unlinked_payments.length > 0 && (
                <div className="px-4 py-2 text-[12.5px] text-high">Unlinked payments: {fn.unlinked_payments.map((u: any) => <Ref key={u.id} id={u.id} onClick={openRef} />)}</div>
              )}
            </div>
            <p className="border-t border-rule px-4 py-2 text-[12px] text-mute">{fn.note} <button className="underline" onClick={() => goTab("finance")}>All payment records</button></p>
          </Collapse>
        </div>

        <div>
          {p.contractor_org_id && <ContractorCard orgId={p.contractor_org_id} projectId={p.id} />}
          <Section title="Where the evidence was taken" kicker={`${p.location_name}`}>
            <SiteMap center={{ lat: p.lat, lng: p.lng }} radius={p.site_radius_m} pins={pins} height={290} onPinClick={openRef} />
            <div className="mt-1.5 flex gap-3 text-[11.5px] text-mute">
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full bg-claim" />contractor</span>
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full bg-observed" />inspection</span>
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-[1px] bg-ink" />approved site ({p.site_radius_m} m)</span>
            </div>
          </Section>

          <Section title="Open issues" hint="Inconsistencies the rules found. Leads to check, not accusations." action={<button className="text-[12.5px] underline" onClick={() => goTab("discrepancies")}>All</button>}>
            <div className="card divide-y divide-rule">
              {open.slice(0, 4).map((x) => (
                <button key={x.id} onClick={() => openRef(x.id)} className="flex w-full items-start gap-2.5 px-4 py-2.5 text-left hover:bg-paper">
                  <Severity s={x.severity} /><span className="text-[13px] leading-snug">{x.title}</span>
                </button>
              ))}
              {!open.length && <div className="px-4 py-3 text-[13px] text-verified">No open discrepancies.</div>}
            </div>
          </Section>

          <Collapse title="Missing evidence" summary={st.outstanding_evidence.length ? `${st.outstanding_evidence.length} item${st.outstanding_evidence.length > 1 ? "s" : ""}` : "none"}>
            <div className="divide-y divide-rule text-[13px]">
              {st.outstanding_evidence.map((o: any) => (
                <div key={o.milestone_id + o.item} className="flex items-center justify-between gap-3 px-4 py-2">
                  <span>{o.item}</span><span className="text-[11.5px] text-mute">{o.milestone}</span>
                </div>
              ))}
              {!st.outstanding_evidence.length && <div className="px-4 py-3 text-verified">All required evidence submitted.</div>}
            </div>
          </Collapse>
        </div>
      </div>
    </div>
  );
}

function Measure({ label, value, sub, note, tone }: { label: string; value: string; sub: string; note: string; tone?: string }) {
  return (
    <div>
      <div className="kicker">{label}<Info text={note} /></div>
      <div className={cx("mt-1 font-serif text-[24px] font-semibold leading-none tabular-nums", tone)}>{value}</div>
      <div className="mt-1 text-[12.5px] text-ink-2">{sub}</div>
    </div>
  );
}
