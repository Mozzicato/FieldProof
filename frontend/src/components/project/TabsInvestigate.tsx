"use client";

import { useEffect, useRef, useState } from "react";
import { api, d, dt, human } from "@/lib/api";
import EvidenceForm from "../EvidenceForm";
import { useSession } from "../Shell";
import { cx, Empty, ErrorNote, Field, Modal, Ref, Section, Severity, Status } from "../ui";
import { useProject } from "./ctx";

// ---------------------------------------------------------------- discrepancies

export function Discrepancies() {
  const { p, disc, reload, openRef } = useProject();
  const { session } = useSession();
  const [show, setShow] = useState<"open" | "all">("open");
  const [raising, setRaising] = useState(false);
  const [scanMsg, setScanMsg] = useState<string | null>(null);
  const rows = disc.filter((x) => show === "all" || !["resolved", "dismissed"].includes(x.status));
  const ms = Object.fromEntries(p.milestones.map((m: any) => [m.id, m.name]));

  async function scan() {
    const r = await api(`/api/projects/${p.id}/discrepancies/scan`, { method: "POST" });
    setScanMsg(r.length ? `${r.length} new discrepancy(ies) detected.` : "Re-scan complete: no new discrepancies.");
    await reload();
  }

  return (
    <Section tour="discrepancies" title="Discrepancies" hint="Where the records disagree, found by nine explainable rules and AI signals. Leads to investigate, not findings of misconduct."
      action={<div className="flex items-center gap-2">
        {scanMsg && <span className="text-[12px] text-mute">{scanMsg}</span>}
        <select className="field !w-36" value={show} onChange={(e) => setShow(e.target.value as any)}><option value="open">Unresolved</option><option value="all">All</option></select>
        <button className="btn-line" onClick={scan}>Re-run checks</button>
        {["verifier", "portfolio_manager", "org_admin", "field_officer"].includes(session.role) && <button className="btn-ink" onClick={() => setRaising(true)}>+ Raise manually</button>}
      </div>}>
      <div className="card divide-y divide-rule">
        {rows.map((x) => (
          <button key={x.id} onClick={() => openRef(x.id)} className="grid w-full items-start gap-1.5 px-4 md:grid-cols-[78px_1fr_170px_150px_130px] md:gap-3 py-3 text-left hover:bg-paper">
            <Severity s={x.severity} />
            <span><span className="text-[13.5px] font-medium leading-snug">{x.title}</span>
              <span className="mt-0.5 block text-[12px] text-mute">{human(x.category)}{x.milestone_id && ` · ${ms[x.milestone_id]}`} · <span className="id">{x.id}</span></span></span>
            <span className="id text-mute">{x.detection_method}</span>
            <span className="text-[12px]">{x.assignee || <span className="text-mute">unassigned</span>}</span>
            <span className="text-right"><Status s={x.status} /></span>
          </button>
        ))}
        {!rows.length && <div className="p-6"><Empty>No discrepancies in this view.</Empty></div>}
      </div>
      {raising && <Modal title="Raise a discrepancy" onClose={() => setRaising(false)}><RaiseForm onDone={async () => { setRaising(false); await reload(); }} /></Modal>}
    </Section>
  );
}

function RaiseForm({ onDone }: { onDone: () => void }) {
  const { p } = useProject();
  const [f, setF] = useState<any>({ category: "quality_concern", severity: "medium", title: "", description: "", milestone_id: "", evidence_refs: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api(`/api/projects/${p.id}/discrepancies`, { body: { ...f, milestone_id: f.milestone_id || null, evidence_refs: f.evidence_refs.split(/[\s,]+/).filter(Boolean) } });
      onDone();
    } catch (x: any) { setError(x.message); }
  }
  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <Field label="Category"><select className="field" value={f.category} onChange={set("category")}>
          {["location_mismatch", "missing_milestone_evidence", "financial_inconsistency", "progress_mismatch", "potential_duplicate_evidence", "quality_concern", "incomplete_handover", "unconfirmed_utilisation"].map((c) => <option key={c} value={c}>{human(c)}</option>)}
        </select></Field>
        <Field label="Severity"><select className="field" value={f.severity} onChange={set("severity")}>{["low", "medium", "high", "critical"].map((s) => <option key={s}>{s}</option>)}</select></Field>
      </div>
      <Field label="Milestone"><select className="field" value={f.milestone_id} onChange={set("milestone_id")}><option value="">—</option>{p.milestones.map((m: any) => <option key={m.id} value={m.id}>{m.seq}. {m.name}</option>)}</select></Field>
      <Field label="Title"><input className="field" value={f.title} onChange={set("title")} required /></Field>
      <Field label="Description"><textarea className="field" rows={3} value={f.description} onChange={set("description")} required /></Field>
      <Field label="Evidence references" hint="Record IDs, e.g. EV-1A2B3C4D FIN-…"><input className="field id" value={f.evidence_refs} onChange={set("evidence_refs")} /></Field>
      <ErrorNote error={error} />
      <button className="btn-ink">Raise discrepancy</button>
    </form>
  );
}

// ---------------------------------------------------------------- assistant

const SUGGESTED = [
  "Explain which records contradict one another.",
  "What evidence supports the reported completion of the structural milestone?",
  "Are there inconsistencies between reported and independently verified progress?",
  "Which milestones lack supporting evidence?",
  "Which financial records relate to this project, and are any payments ahead of the evidence?",
  "What information is required before this project can be marked verified?",
];

const TYPE: Record<string, [string, string]> = {
  verified_fact: ["Verified fact", "border-verified text-verified bg-verified-soft"],
  reported_claim: ["Reported claim", "border-claim text-claim bg-claim-soft"],
  missing_information: ["Missing information", "border-high text-high bg-high/10"],
  analytical_recommendation: ["Analysis / recommendation", "border-observed text-observed bg-observed-soft"],
};

export function Assistant() {
  const { p, openRef } = useProject();
  const { aiEnabled } = useSession();
  const [q, setQ] = useState("");
  const [thread, setThread] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [thread, busy]);

  async function ask(question: string) {
    if (!question.trim()) return;
    setBusy(true); setError(null); setQ("");
    try {
      const r = await api(`/api/projects/${p.id}/assistant`, { body: { question } });
      setThread((t) => [...t, r]);
    } catch (x: any) { setError(x.message); } finally { setBusy(false); }
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_300px]">
      <div>
        <Section tour="assistant" title="Investigation assistant" kicker={aiEnabled ? "AI (Groq) · answers cite project records" : "Rules mode · set GROQ_API_KEY for free-form analysis"}>
          <div className="space-y-5">
            {!thread.length && !busy && <Empty>Ask about this project. Every statement is classified and cites the records it relies on; uncited statements are never shown as facts.</Empty>}
            {thread.map((r, i) => (
              <div key={i} className="card p-5">
                <div className="mb-2 text-[12.5px] text-mute">Q · {r.question}</div>
                <p className="font-serif text-[17px] leading-snug">{r.summary}</p>
                <div className="mt-4 space-y-2">
                  {r.statements.map((s: any, j: number) => {
                    const [label, tone] = TYPE[s.type] || [s.type, ""];
                    return (
                      <div key={j} className="grid grid-cols-1 gap-1 sm:grid-cols-[150px_1fr] sm:gap-3">
                        <span className={cx("h-fit rounded-[2px] border-l-2 px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-wider", tone)}>{label}</span>
                        <div className="text-[13.5px] leading-relaxed">
                          {s.text}
                          {s.record_refs.length > 0 && <span className="ml-1 inline-flex flex-wrap gap-1 align-middle">{s.record_refs.map((x: string) => <Ref key={x} id={x} onClick={openRef} />)}</span>}
                          {s.downgraded && <span className="ml-1 text-[11px] text-mute">(no citation — shown as analysis)</span>}
                        </div>
                      </div>
                    );
                  })}
                </div>
                <div className="mt-3 border-t border-rule pt-2 text-[11px] text-mute">
                  Engine: {r.engine}{r.engine_error && ` (AI unavailable: ${r.engine_error}; rule-based answer shown)`} · {dt(r.asked_at)} · logged to audit trail. AI output assists reviewers; it is not a verification decision.
                </div>
              </div>
            ))}
            {busy && <div className="card animate-pulse p-5 text-mute">Reading project records…</div>}
            <div ref={end} />
          </div>
        </Section>
        <form onSubmit={(e) => { e.preventDefault(); ask(q); }} className="sticky bottom-4 flex gap-2 rounded-[4px] border border-ink-2 bg-sheet p-2 shadow-lg">
          <input className="flex-1 bg-transparent px-2 text-[14px] outline-none" placeholder="Ask about evidence, payments, milestones…" value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="btn-ink" disabled={busy}>Ask</button>
        </form>
        <div className="mt-2"><ErrorNote error={error} /></div>
      </div>
      <div>
        <div className="kicker mb-2 mt-9">Suggested questions</div>
        <div className="space-y-1.5">
          {SUGGESTED.map((s) => <button key={s} onClick={() => ask(s)} disabled={busy} className="block w-full rounded-[3px] border border-rule bg-sheet px-3 py-2 text-left text-[12.5px] hover:border-ink-2">{s}</button>)}
        </div>
        <div className="mt-6 space-y-1.5 text-[11.5px] text-mute">
          {Object.values(TYPE).map(([l, tone]) => <div key={l}><span className={cx("mr-1.5 inline-block h-2.5 w-2.5 border-l-2", tone)} />{l}</div>)}
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- handover & utilisation

const OP = ["not_completed", "completed_awaiting_handover", "handed_over", "operational", "partially_operational", "non_operational", "requires_reassessment"];

export function Handover() {
  const { p, docs, reload, openRef } = useProject();
  const { session } = useSession();
  const [h, setH] = useState<any>(null);
  const [mode, setMode] = useState<null | "handover" | "check" | "feedback">(null);
  const load = () => api(`/api/projects/${p.id}/handover`).then(setH);
  useEffect(() => { load(); }, [p.id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!h) return null;
  const done = async () => { setMode(null); await reload(); await load(); };
  const reviewer = ["verifier", "portfolio_manager"].includes(session.role);

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Section title="Handover" kicker={`Status: ${human(h.handover_status)}`}
        action={["project_manager", "portfolio_manager", "org_admin"].includes(session.role) && <button className="btn-ink" onClick={() => setMode("handover")}>Record handover</button>}>
        <p className="mb-3 text-[12.5px] text-mute">Completion is not service delivery. A project is never marked successful because construction is reported complete.</p>
        <div className="space-y-2">
          {h.handovers.map((x: any) => (
            <div key={x.id} className="card p-4 text-[13px]">
              <div className="flex items-center gap-2"><span className="id">{x.id}</span><b>{x.receiving_institution}</b><span className="text-mute">{d(x.handover_date)}</span></div>
              <div className="mt-1">Certificate: {x.document_id ? <Ref id={x.document_id} onClick={openRef} /> : <span className="text-high">not uploaded</span>}</div>
              <div className="mt-0.5">Verified by: {x.verified_by || <span className="text-mute">not yet verified</span>}</div>
              {x.notes && <p className="mt-1 text-mute">{x.notes}</p>}
              {reviewer && !x.verified_by && <button className="btn-line mt-2" onClick={async () => { await api(`/api/handovers/${x.id}/verify`, { method: "POST" }); load(); }}>Verify handover</button>}
            </div>
          ))}
          {!h.handovers.length && <Empty>No handover recorded.</Empty>}
        </div>
      </Section>
      <Section title="Post-completion utilisation" kicker="Is the facility used by its intended beneficiaries?"
        action={session.role !== "viewer" && <div className="flex gap-2"><button className="btn-line" onClick={() => setMode("feedback")}>Beneficiary feedback</button><button className="btn-ink" onClick={() => setMode("check")}>Record check</button></div>}>
        <div className="space-y-2">
          {h.utilisation_checks.map((u: any) => (
            <div key={u.id} className="card p-4 text-[13px]">
              <div className="flex items-center gap-2"><span className="id">{u.id}</span><Status s={u.operational_status === "operational" ? "verified" : u.operational_status === "non_operational" ? "rejected" : "under_review"} /><b>{human(u.operational_status)}</b><span className="text-mute">{d(u.check_date)} · {u.recorded_by}</span></div>
              <p className="mt-1">{u.observations}</p>
              {u.maintenance_issues && <p className="mt-1 text-[12.5px]"><b>Maintenance:</b> {u.maintenance_issues}</p>}
              {u.beneficiary_feedback && <p className="mt-1 text-[12.5px]"><b>Beneficiaries:</b> {u.beneficiary_feedback}</p>}
            </div>
          ))}
          {!h.utilisation_checks.length && <Empty>No utilisation evidence yet.</Empty>}
        </div>
      </Section>
      {mode === "handover" && <Modal title="Record handover" onClose={() => setMode(null)}><HandoverForm docs={docs} onDone={done} /></Modal>}
      {mode === "check" && <Modal title="Record utilisation check" onClose={() => setMode(null)}><CheckForm onDone={done} /></Modal>}
      {mode === "feedback" && <Modal title="Beneficiary feedback" onClose={() => setMode(null)}><EvidenceForm project={p} milestones={p.milestones} onDone={() => reload()} /></Modal>}
    </div>
  );
}

function HandoverForm({ docs, onDone }: { docs: any[]; onDone: () => void }) {
  const { p } = useProject();
  const [f, setF] = useState<any>({ handover_date: "", receiving_institution: "", document_id: "", notes: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { await api(`/api/projects/${p.id}/handovers`, { body: { ...f, handover_date: f.handover_date || null, document_id: f.document_id || null } }); onDone(); } catch (x: any) { setError(x.message); }
  }
  return (
    <form onSubmit={submit} className="space-y-3">
      <Field label="Handover date"><input className="field" type="date" value={f.handover_date} onChange={set("handover_date")} required /></Field>
      <Field label="Receiving institution or beneficiary"><input className="field" value={f.receiving_institution} onChange={set("receiving_institution")} required /></Field>
      <Field label="Handover certificate" hint="Upload it under Finance → Project documents as 'handover certificate' first.">
        <select className="field" value={f.document_id} onChange={set("document_id")}><option value="">— none —</option>{docs.filter((x) => x.kind !== "evidence_media").map((x) => <option key={x.id} value={x.id}>{x.filename}</option>)}</select>
      </Field>
      <Field label="Notes"><textarea className="field" rows={2} value={f.notes} onChange={set("notes")} /></Field>
      <ErrorNote error={error} />
      <button className="btn-ink">Record handover</button>
    </form>
  );
}

function CheckForm({ onDone }: { onDone: () => void }) {
  const { p } = useProject();
  const [f, setF] = useState<any>({ check_date: new Date().toISOString().slice(0, 10), operational_status: "operational", observations: "", maintenance_issues: "", beneficiary_feedback: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { await api(`/api/projects/${p.id}/utilisation-checks`, { body: f }); onDone(); } catch (x: any) { setError(x.message); }
  }
  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <Field label="Date"><input className="field" type="date" value={f.check_date} onChange={set("check_date")} /></Field>
        <Field label="Operational status"><select className="field" value={f.operational_status} onChange={set("operational_status")}>{OP.map((o) => <option key={o} value={o}>{human(o)}</option>)}</select></Field>
      </div>
      <Field label="Observations"><textarea className="field" rows={2} value={f.observations} onChange={set("observations")} required /></Field>
      <Field label="Maintenance issues"><textarea className="field" rows={2} value={f.maintenance_issues} onChange={set("maintenance_issues")} /></Field>
      <Field label="Beneficiary feedback (no identifying details without consent)"><textarea className="field" rows={2} value={f.beneficiary_feedback} onChange={set("beneficiary_feedback")} /></Field>
      <ErrorNote error={error} />
      <button className="btn-ink">Save check</button>
    </form>
  );
}

// ---------------------------------------------------------------- audit

export function Audit() {
  const { p, openRef } = useProject();
  const [a, setA] = useState<any>(null);
  useEffect(() => { api(`/api/projects/${p.id}/audit`).then(setA); }, [p.id]);
  if (!a) return null;
  return (
    <Section title="Project history" kicker="Append-only, hash-chained audit trail"
      action={<span className={cx("rounded-full border px-3 py-1 text-[12px] font-medium", a.chain.intact ? "border-verified/40 bg-verified-soft text-verified" : "border-critical bg-critical/10 text-critical")}>
        {a.chain.intact ? `✓ Chain intact · ${a.chain.checked} events verified` : `✗ Chain broken at #${a.chain.broken_at_seq}`}</span>}>
      <div className="card">
        {a.events.map((e: any) => (
          <div key={e.seq} className="grid gap-1 border-b md:grid-cols-[50px_150px_1fr_1.4fr] md:gap-3 border-rule px-4 py-2 text-[12.5px] last:border-0">
            <span className="id text-mute">#{e.seq}</span>
            <span className="text-mute">{dt(e.ts)}</span>
            <span><b className="font-medium">{e.action}</b> <Ref id={e.entity_id} onClick={/^(EV|DSC|FIN|MS|DOC|PRJ|VD)-/.test(e.entity_id) ? openRef : undefined} />
              <span className="block text-[11.5px] text-mute">{e.actor}</span></span>
            <span className="truncate font-mono text-[11px] text-mute" title={JSON.stringify(e.data)}>{summarise(e.data)}<span className="block text-[10px] opacity-60">hash {e.hash.slice(0, 16)}…</span></span>
          </div>
        ))}
      </div>
    </Section>
  );
}

function summarise(data: any) {
  if (!data) return "";
  if (data.title) return data.title;
  if (data.from !== undefined && data.to !== undefined && typeof data.to !== "object") return `${data.from} → ${data.to}`;
  return Object.entries(data).slice(0, 4).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join(" · ");
}
