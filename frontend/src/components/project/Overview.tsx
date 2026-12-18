"use client";

import { human, money, moneyShort, pct } from "@/lib/api";
import { ContractorCard } from "../ContractorRecord";
import { Ledger, LedgerKey } from "../Ledger";
import SiteMap from "../SiteMap";
import ReleaseGate from "./ReleaseGate";
import Timeline from "./Timeline";
import { cx, Ref, Section, Severity } from "../ui";
import { useProject } from "./ctx";

export default function Overview({ goTab }: { goTab: (t: string) => void }) {
  const { p, evidence, disc, openRef } = useProject();
  const st = p.state, pr = st.progress, fn = st.finance, me = st.measures, cur = p.currency;
  const gap = pr.reported_pct - pr.observed_pct;
  const open = disc.filter((x) => !["resolved", "dismissed"].includes(x.status));
  const pins = evidence.filter((e) => e.lat != null).map((e) => ({
    lat: e.lat, lng: e.lng, id: e.id,
    color: e.kind === "contractor_report" ? "#c2620a" : e.kind === "field_inspection" ? "#2c5d84" : "#2f6b4f",
    label: `${e.id} · ${human(e.kind)} · ${e.distance_from_site_m != null ? Math.round(e.distance_from_site_m) + " m from site" : ""}`,
  }));

  return (
    <div>
      {/* Assurance position — the key demonstration moment */}
      <div className="card mb-6 overflow-hidden" data-tour="position">
        <div className="grid grid-cols-1 lg:grid-cols-[1.25fr_1fr]">
          <div className="border-b border-rule p-5 md:p-6 lg:border-r lg:border-b-0">
            <div className="kicker">Assurance position</div>
            <p className="mt-2 font-serif text-[18px] leading-snug md:text-[21px]">
              {gap > 0 ? (
                <>The reported completion of <span className="text-claim">{pct(pr.reported_pct)}</span> is not yet independently supported. Field inspection supports <span className="text-observed">{pct(pr.observed_pct)}</span>, and <span className="text-verified">{pct(pr.verified_pct)}</span> carries a human verification decision — while <b>{pct(fn.disbursed_pct_of_contract)}</b> of the contract value has been disbursed.</>
              ) : (
                <>Reported completion of {pct(pr.reported_pct)} is consistent with independent observation ({pct(pr.observed_pct)}); {pct(pr.verified_pct)} is human-verified.</>
              )}
            </p>
            <div className="mt-5"><Ledger reported={pr.reported_pct} observed={pr.observed_pct} verified={pr.verified_pct} paid={fn.disbursed_pct_of_contract} /></div>
            <p className="mt-4 text-[11.5px] text-mute">{pr.note}</p>
          </div>
          <div className="grid grid-rows-4 divide-y divide-rule">
            <Measure label="Evidence completeness" value={me.evidence_completeness.pct == null ? "—" : pct(me.evidence_completeness.pct)}
              sub={`${me.evidence_completeness.satisfied} of ${me.evidence_completeness.required} required items`} note={me.evidence_completeness.explanation} />
            <Measure label="Evidence consistency" value={`${me.evidence_consistency.open_discrepancies} open`} tone={me.evidence_consistency.open_discrepancies ? "text-high" : "text-verified"}
              sub={(["critical", "high", "medium", "low"] as const).filter((k) => me.evidence_consistency.by_severity[k]).map((k) => `${me.evidence_consistency.by_severity[k]} ${k}`).join(" · ") || "no unresolved discrepancies"}
              note={me.evidence_consistency.explanation} />
            <Measure label="Inspection freshness" value={me.observation_freshness.mean_confidence_pct == null ? "—" : pct(me.observation_freshness.mean_confidence_pct)}
              tone={me.observation_freshness.stale_milestones ? "text-high" : me.observation_freshness.mean_confidence_pct != null && me.observation_freshness.mean_confidence_pct < 60 ? "text-medium" : "text-observed"}
              sub={me.observation_freshness.oldest_age_days == null ? "no unverified claims rely on an inspection"
                : `confidence · oldest relied-on inspection ${me.observation_freshness.oldest_age_days} days${me.observation_freshness.stale_milestones ? ` · ${me.observation_freshness.stale_milestones} stale` : ""}`}
              note={me.observation_freshness.explanation} />
            <Measure label="Verification confidence" value={pct(me.verification_confidence.pct_of_reported_verified)} tone="text-verified"
              sub="of reported progress is human-verified" note={me.verification_confidence.explanation} />
          </div>
        </div>
      </div>

      <ReleaseGate />
      <Timeline />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1.35fr_1fr]">
        <div>
          <Section title="Milestones: claim against evidence" kicker="Reported · observed · verified · paid" action={<button className="text-[12.5px] underline" onClick={() => goTab("milestones")}>Manage</button>}>
            <div className="card divide-y divide-rule">
              {st.milestones.map((m: any) => {
                const paidPct = m.payment_amount ? (100 * m.paid_amount) / m.payment_amount : null;
                return (
                  <button key={m.id} onClick={() => openRef(m.id)} className="grid w-full items-center gap-2 px-4 py-3 text-left hover:bg-paper sm:grid-cols-[180px_1fr] sm:gap-4">
                    <div>
                      <div className="text-[13px] font-semibold leading-tight">{m.seq}. {m.name}</div>
                      <div className="mt-0.5 text-[11.5px] text-mute">weight {pct(m.weight_pct)} · paid {moneyShort(m.paid_amount, cur)}/{moneyShort(m.payment_amount, cur)}</div>
                      {m.outstanding_evidence.length > 0 && m.reported_pct > 0 && <div className="mt-0.5 text-[11.5px] text-high">{m.outstanding_evidence.length} evidence item(s) missing</div>}
                      {m.observed_age_days != null && (
                        <div className={cx("mt-0.5 text-[11.5px]", m.observed_stale ? "text-high" : "text-mute")}>
                          inspected {m.observed_age_days}d ago · {pct(m.observed_confidence_pct)} confidence{m.observed_stale ? " · stale" : ""}
                        </div>
                      )}
                    </div>
                    <Ledger compact reported={m.reported_pct} observed={m.observed_pct} verified={m.verified_pct} paid={paidPct} />
                  </button>
                );
              })}
            </div>
            <div className="mt-2"><LedgerKey /></div>
          </Section>

          <Section title="Financial reconciliation" kicker="Payment schedule aware" action={<button className="text-[12.5px] underline" onClick={() => goTab("finance")}>Records</button>}>
            <div className="card divide-y divide-rule text-[13px]">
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
            <p className="mt-1.5 text-[11.5px] text-mute">{fn.note}</p>
          </Section>
        </div>

        <div>
          {p.contractor_org_id && <ContractorCard orgId={p.contractor_org_id} projectId={p.id} />}
          <Section title="Site and evidence locations" kicker={`${p.location_name}`}>
            <SiteMap center={{ lat: p.lat, lng: p.lng }} radius={p.site_radius_m} pins={pins} height={290} onPinClick={openRef} />
            <div className="mt-1.5 flex gap-3 text-[11.5px] text-mute">
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full bg-claim" />contractor</span>
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full bg-observed" />inspection</span>
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-[1px] bg-ink" />approved site ({p.site_radius_m} m)</span>
            </div>
          </Section>

          <Section title="Open discrepancies" kicker="Rule-detected · reviewed by people" action={<button className="text-[12.5px] underline" onClick={() => goTab("discrepancies")}>All</button>}>
            <div className="card divide-y divide-rule">
              {open.slice(0, 6).map((x) => (
                <button key={x.id} onClick={() => openRef(x.id)} className="flex w-full items-start gap-2.5 px-4 py-2.5 text-left hover:bg-paper">
                  <Severity s={x.severity} /><span className="text-[13px] leading-snug">{x.title}</span>
                </button>
              ))}
              {!open.length && <div className="px-4 py-3 text-[13px] text-verified">No open discrepancies.</div>}
            </div>
          </Section>

          <Section title="Outstanding evidence" kicker="Required before verification">
            <div className="card divide-y divide-rule text-[13px]">
              {st.outstanding_evidence.map((o: any) => (
                <div key={o.milestone_id + o.item} className="flex items-center justify-between gap-3 px-4 py-2">
                  <span>{o.item}</span><span className="text-[11.5px] text-mute">{o.milestone}</span>
                </div>
              ))}
              {!st.outstanding_evidence.length && <div className="px-4 py-3 text-verified">All required evidence submitted.</div>}
            </div>
          </Section>
        </div>
      </div>
    </div>
  );
}

function Measure({ label, value, sub, note, tone }: { label: string; value: string; sub: string; note: string; tone?: string }) {
  return (
    <div className="px-5 py-3.5" title={note}>
      <div className="kicker">{label}</div>
      <div className="mt-1 flex items-baseline gap-3">
        <span className={cx("font-serif text-[26px] font-semibold leading-none tabular-nums", tone)}>{value}</span>
        <span className="text-[12px] text-mute">{sub}</span>
      </div>
      <div className="mt-1 text-[11px] text-mute">{note}</div>
    </div>
  );
}
