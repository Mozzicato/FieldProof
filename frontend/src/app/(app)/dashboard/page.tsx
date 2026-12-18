"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Ledger, LedgerKey } from "@/components/Ledger";
import { useSession } from "@/components/Shell";
import { Empty, ErrorNote, Severity, Stat } from "@/components/ui";
import { api, human, moneyShort, pct } from "@/lib/api";
import { TONE, Verdict } from "@/lib/verdict";

const projectVerdict = (p: any): Verdict => p.verdict;

export default function Dashboard() {
  const { session } = useSession();
  const [projects, setProjects] = useState<any[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api("/api/projects").then(setProjects).catch((e) => setError(e.message));
  }, []);

  const canCreate = ["org_admin", "portfolio_manager"].includes(session.role);
  const ps = projects || [];
  const openCount = ps.reduce((n, p) => n + p.measures.evidence_consistency.open_discrepancies, 0);
  const crit = ps.reduce((n, p) => n + p.measures.evidence_consistency.by_severity.critical + p.measures.evidence_consistency.by_severity.high, 0);
  const disbursed = ps.reduce((n, p) => n + (p.finance.disbursed || 0), 0);
  const contract = ps.reduce((n, p) => n + (p.finance.adjusted_contract_value || 0), 0);
  const ahead = ps.reduce((n, p) => n + (p.gate?.paid_ahead_of_verified || 0), 0);
  const holds = ps.reduce((n, p) => n + (p.gate?.holds || 0), 0);

  return (
    <div className="mx-auto max-w-[1200px] px-4 py-6 md:px-8 md:py-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="kicker">{session.org.name}</div>
          <h1 className="font-serif text-[26px] font-semibold tracking-tight md:text-[30px]">Portfolio assurance</h1>
          <p className="mt-1 text-[14px] text-ink-2">Every project, with one call on whether the evidence supports paying. Projects needing action come first.</p>
        </div>
        {canCreate && <Link href="/projects/new" className="btn-ink">+ Register project</Link>}
      </div>
      <ErrorNote error={error} />

      <div className="card mb-6 grid grid-cols-2 [&>*]:border-rule max-md:[&>*]:border-b md:grid-cols-5 md:divide-x md:divide-rule" data-tour="portfolio">
        <Stat label="Projects" value={ps.length} sub={[`${ps.filter((p) => p.is_simulated).length} simulated`, ps.some((p) => p.data_source === "public_record") && `${ps.filter((p) => p.data_source === "public_record").length} real (public record)`].filter(Boolean).join(" · ")} />
        <Stat label="Paid so far" value={moneyShort(disbursed)} sub={`of ${moneyShort(contract)} (${contract ? pct((100 * disbursed) / contract) : "—"})`} />
        <Stat label="Paid ahead of verified work" value={moneyShort(ahead)} sub={`${holds} milestone payment${holds === 1 ? "" : "s"} on hold`} tone={ahead ? "text-critical" : "text-verified"} />
        <Stat label="Open issues" value={openCount} sub="records that disagree" tone={openCount ? "text-high" : ""} />
        <Stat label="Serious issues" value={crit} sub="need an independent reviewer" tone={crit ? "text-critical" : ""} />
      </div>

      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-serif text-[19px] font-semibold">Projects</h2>
        <LedgerKey />
      </div>

      {projects && !projects.length && <Empty>No projects yet.{canCreate && " Register the first one to start building its evidence record."}</Empty>}
      <div className="space-y-3">
        {[...ps].sort((a, b) => ({ stop: 0, check: 1, go: 2 }[projectVerdict(a).tone] - { stop: 0, check: 1, go: 2 }[projectVerdict(b).tone])).map((p) => {
          const m = p.measures;
          const v = projectVerdict(p);
          const sev = m.evidence_consistency.by_severity;
          return (
            <Link key={p.id} href={`/projects/${p.id}`} className="card relative grid gap-4 overflow-hidden px-4 py-4 pl-5 transition hover:border-ink-2 sm:grid-cols-2 md:px-5 md:pl-6 lg:grid-cols-[1.5fr_1.3fr_.9fr_.9fr] lg:gap-6">
              <span className={`absolute inset-y-0 left-0 w-1.5 ${TONE[v.tone].bar}`} />
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="id text-mute">{p.ref}</span>
                  {p.is_simulated && <span className="rounded-[2px] bg-claim-soft px-1.5 text-[10px] font-semibold uppercase tracking-wider text-claim">Simulated</span>}
                  {p.data_source === "public_record" && <span className="rounded-[2px] bg-observed-soft px-1.5 text-[10px] font-semibold uppercase tracking-wider text-observed">Real · public record</span>}
                </div>
                <div className="mt-0.5 font-semibold leading-snug">{p.name}</div>
                <span className={`mt-1.5 inline-block rounded-[2px] px-1.5 py-0.5 text-[11px] font-bold uppercase tracking-wider ${TONE[v.tone].chip}`}>{v.label}</span>
                <div className="mt-1 text-[12px] text-mute">{p.location_name} · {human(p.lifecycle_stage)} · {p.contractor || "no contractor"}</div>
              </div>
              <div className="pt-1">
                <Ledger compact reported={p.progress.reported_pct} observed={p.progress.observed_pct} verified={p.progress.verified_pct}
                  paid={p.finance.disbursed_pct_of_contract} />
              </div>
              <div className="text-[12px]">
                <div className="kicker">Disbursed</div>
                <div className="mt-0.5 font-serif text-[18px] font-semibold">{moneyShort(p.finance.disbursed, p.currency)}</div>
                <div className="text-mute">{pct(p.finance.disbursed_pct_of_contract)} of contract</div>
                {p.gate?.paid_ahead_of_verified > 0 && <div className="mt-0.5 font-medium text-critical">{moneyShort(p.gate.paid_ahead_of_verified, p.currency)} ahead of verified</div>}
              </div>
              <div className="text-[12px]">
                <div className="kicker">Open issues</div>
                <div className="mt-1 flex flex-wrap gap-1">
                  {(["critical", "high", "medium", "low"] as const).filter((k) => sev[k]).map((k) => (
                    <span key={k} className="flex items-center gap-1"><Severity s={k} /><span className="tabular-nums">{sev[k]}</span></span>
                  ))}
                  {!m.evidence_consistency.open_discrepancies && <span className="text-verified">None open</span>}
                </div>
                <div className="mt-1.5 text-mute">Evidence {m.evidence_completeness.satisfied}/{m.evidence_completeness.required} required items</div>
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
