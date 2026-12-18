"use client";

import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { ProjectCtx, ProjectData } from "@/components/project/ctx";
import Community from "@/components/project/Community";
import Overview from "@/components/project/Overview";
import RecordDrawer from "@/components/project/RecordDrawer";
import { Assistant, Audit, Discrepancies, Handover } from "@/components/project/TabsInvestigate";
import { EvidenceTab, Finance, Milestones } from "@/components/project/TabsRecords";
import { cx, ErrorNote } from "@/components/ui";
import { api, d, download, human } from "@/lib/api";

const TABS = [
  ["overview", "Overview"], ["milestones", "Milestones"], ["finance", "Finance"], ["evidence", "Evidence"],
  ["discrepancies", "Discrepancies"], ["assistant", "Investigate"], ["community", "Community"], ["handover", "Handover & use"], ["audit", "History"],
] as const;

function ProjectWorkspace() {
  const { id } = useParams<{ id: string }>();
  const search = useSearchParams();
  const router = useRouter();
  const tab = search.get("tab") || "overview";
  const [data, setData] = useState<Omit<ProjectData, "reload" | "openRef"> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ref, setRef] = useState<string | null>(null);
  const [exportOpen, setExportOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const reload = useCallback(async () => {
    try {
      const [p, evidence, fin, disc, docs] = await Promise.all([
        api(`/api/projects/${id}`), api(`/api/projects/${id}/evidence`), api(`/api/projects/${id}/financial-records`),
        api(`/api/projects/${id}/discrepancies`), api(`/api/projects/${id}/documents`),
      ]);
      setData({ p, evidence, fin, disc, docs });
    } catch (e: any) {
      setError(e.message);
    }
  }, [id]);
  useEffect(() => { reload(); }, [reload]);

  const goTab = (t: string) => router.replace(`/projects/${id}?tab=${t}`, { scroll: false });

  if (error) return <div className="p-8"><ErrorNote error={error} /></div>;
  if (!data) return <div className="p-8 text-mute">Loading project…</div>;
  const { p, disc } = data;
  const open = disc.filter((x) => !["resolved", "dismissed"].includes(x.status)).length;

  async function memo() {
    setBusy(true);
    try { await download(`/api/projects/${id}/payment-memo.pdf`, `${p.ref}-payment-memo.pdf`); } finally { setBusy(false); }
  }

  async function report() {
    setBusy(true);
    try { await download(`/api/projects/${id}/report.pdf`, `${p.ref}-assurance-report.pdf`); } finally { setBusy(false); }
  }

  return (
    <ProjectCtx.Provider value={{ ...data, reload, openRef: setRef }}>
      <div className="border-b border-rule bg-sheet/80">
        <div className="mx-auto max-w-[1280px] px-4 pt-5 md:px-8 md:pt-6">
          {p.is_simulated && <div className="mb-3 inline-block rounded-[2px] bg-claim px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-widest text-white">Simulated data · fictional demonstration project</div>}
          {p.data_source === "public_record" && <div className="mb-3 inline-block rounded-[2px] bg-observed px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-widest text-white">Real project · from the public record · not yet inspected by FieldProof</div>}
          <div className="flex flex-col items-start justify-between gap-4 lg:flex-row lg:gap-6">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-mute">
                <span className="id font-medium text-ink">{p.ref}</span><span className="id">{p.id}</span>
                <span>Funding {p.funding_ref || "—"}</span><span>Contract {p.contract_ref || "—"}</span>
              </div>
              <h1 className="mt-1 font-serif text-[22px] leading-tight font-semibold tracking-tight md:text-[27px]">{p.name}</h1>
              <div className="mt-1 text-[12.5px] text-mute">
                {p.location_name} · {human(p.lifecycle_stage)} · {d(p.planned_start)} → {d(p.expected_completion)} ·
                {" "}Funder <b className="font-medium text-ink-2">{p.funder || "—"}</b> · Implementer <b className="font-medium text-ink-2">{p.implementer || "—"}</b> · Contractor <b className="font-medium text-ink-2">{p.contractor || "—"}</b>
                {p.monitor && <> · Monitor <b className="font-medium text-ink-2">{p.monitor}</b></>}
              </div>
            </div>
            <div className="relative flex shrink-0 flex-wrap gap-2">
              <button className="btn-line" onClick={() => setExportOpen(!exportOpen)}>Export CSV ▾</button>
              {exportOpen && (
                <div className="absolute left-0 top-9 z-20 w-48 rounded-[3px] border border-rule bg-sheet py-1 shadow-lg">
                  {["milestones", "financial_records", "evidence", "discrepancies", "decisions"].map((k) => (
                    <button key={k} className="block w-full px-3 py-1.5 text-left text-[13px] hover:bg-paper"
                      onClick={() => { setExportOpen(false); download(`/api/projects/${id}/export/${k}.csv`, `${p.ref}-${k}.csv`); }}>{human(k)}</button>
                  ))}
                </div>
              )}
              {p.data_source !== "public_record" && <button className="btn-claim" data-tour="memo" onClick={memo} disabled={busy}>Payment memo to sign (PDF)</button>}
              <button className="btn-ink" data-tour="report" onClick={report} disabled={busy}>{busy ? "Generating…" : "Assurance report (PDF)"}</button>
            </div>
          </div>
          <nav className="-mx-4 mt-5 flex gap-1 overflow-x-auto px-4 md:mx-0 md:px-0">
            {TABS.map(([k, l]) => (
              <button key={k} onClick={() => goTab(k)}
                className={cx("relative -mb-px shrink-0 whitespace-nowrap border-b-2 px-3 py-2 text-[13px] font-medium transition", tab === k ? "border-claim text-ink" : "border-transparent text-mute hover:text-ink")}>
                {l}{k === "discrepancies" && open > 0 && <span className="ml-1.5 rounded-full bg-high px-1.5 text-[10.5px] text-white">{open}</span>}
              </button>
            ))}
          </nav>
        </div>
      </div>
      <div className="mx-auto max-w-[1280px] px-4 py-5 md:px-8 md:py-6">
        {tab === "overview" && <Overview goTab={goTab} />}
        {tab === "milestones" && <Milestones />}
        {tab === "finance" && <Finance />}
        {tab === "evidence" && <EvidenceTab />}
        {tab === "discrepancies" && <Discrepancies />}
        {tab === "assistant" && <Assistant />}
        {tab === "community" && <Community />}
        {tab === "handover" && <Handover />}
        {tab === "audit" && <Audit />}
      </div>
      {ref && <RecordDrawer id={ref} onClose={() => { setRef(null); reload(); }} />}
    </ProjectCtx.Provider>
  );
}

export default function Page() {
  return <Suspense fallback={<div className="p-8 text-mute">Loading…</div>}><ProjectWorkspace /></Suspense>;
}
