"use client";

import { useState } from "react";
import { api, d, dt, human, money, pct } from "@/lib/api";
import EvidenceForm, { kindsFor } from "../EvidenceForm";
import { Ledger } from "../Ledger";
import { useSession } from "../Shell";
import { cx, Empty, ErrorNote, Field, Kind, Modal, Ref, Section, Status } from "../ui";
import { useProject } from "./ctx";

const EDITORS = ["org_admin", "portfolio_manager", "project_manager"];

// ---------------------------------------------------------------- milestones

export function Milestones() {
  const { session } = useSession();
  const { p, reload, openRef } = useProject();
  const [adding, setAdding] = useState(false);
  const [reporting, setReporting] = useState<string | null>(null);
  const canEdit = EDITORS.includes(session.role) && (session.role !== "project_manager" || !p.milestones.length || true);
  const canReport = kindsFor(session.role, session.org.id, p).some(([k]) => k === "contractor_report");
  const totalW = p.milestones.reduce((n: number, m: any) => n + m.weight_pct, 0);
  const totalPay = p.milestones.reduce((n: number, m: any) => n + m.payment_amount, 0);

  return (
    <Section title="Milestones" kicker={`Weights total ${pct(totalW)} · payment schedule ${money(totalPay, p.currency)} of ${money(p.contract_value, p.currency)}`}
      action={canEdit && <button className="btn-ink" onClick={() => setAdding(true)}>+ Add milestone</button>}>
      {!p.milestones.length && <Empty>No milestones yet. Define the delivery stages, their completion criteria, required evidence and payment schedule.</Empty>}
      <div className="space-y-3">
        {p.state.milestones.map((m: any) => {
          const md = p.milestones.find((x: any) => x.id === m.id);
          return (
            <div key={m.id} className="card grid gap-4 p-4 md:grid-cols-[1.2fr_1fr_1fr] md:gap-6">
              <div>
                <div className="flex items-center gap-2"><span className="font-serif text-[16px] font-semibold">{m.seq}. {m.name}</span><Ref id={m.id} onClick={openRef} /></div>
                <div className="mt-1 text-[12.5px] text-mute">{md?.completion_criteria}</div>
                <div className="mt-2 text-[12px]">Due {d(m.due_date)} · weight {pct(m.weight_pct)} · scheduled payment {money(m.payment_amount, p.currency)}</div>
                {canReport && <button className="btn-claim mt-3 !py-1 text-[12px]" onClick={() => setReporting(m.id)}>Report progress</button>}
              </div>
              <div className="pt-1"><Ledger reported={m.reported_pct} observed={m.observed_pct} verified={m.verified_pct}
                paid={m.payment_amount ? (100 * m.paid_amount) / m.payment_amount : null} /></div>
              <div className="text-[12.5px]">
                <div className="kicker mb-1">Required evidence</div>
                {m.required_evidence.map((r: string) => (
                  <div key={r} className="flex items-start gap-1.5 py-0.5">
                    <span className={m.evidence_by_item[r]?.length ? "text-verified" : "text-high"}>{m.evidence_by_item[r]?.length ? "✓" : "✗"}</span>
                    <span>{r}</span>
                    <span className="ml-auto flex gap-1">{m.evidence_by_item[r]?.slice(0, 2).map((e: string) => <Ref key={e} id={e} onClick={openRef} />)}</span>
                  </div>
                ))}
                {!m.required_evidence.length && <span className="text-mute">None specified</span>}
              </div>
            </div>
          );
        })}
      </div>
      {adding && <Modal title="Add milestone" onClose={() => setAdding(false)}><MilestoneForm onDone={async () => { setAdding(false); await reload(); }} /></Modal>}
      {reporting && (
        <Modal title="Report milestone progress" onClose={() => { setReporting(null); reload(); }}>
          <EvidenceForm project={p} milestones={p.milestones} defaultMilestone={reporting} onDone={() => reload()} />
        </Modal>
      )}
    </Section>
  );
}

function MilestoneForm({ onDone }: { onDone: () => void }) {
  const { p } = useProject();
  const [f, setF] = useState<any>({ name: "", description: "", due_date: "", completion_criteria: "", deliverables: "", required_evidence: "", weight_pct: "", payment_amount: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api(`/api/projects/${p.id}/milestones`, { body: { ...f, due_date: f.due_date || null, weight_pct: +f.weight_pct || 0, payment_amount: +f.payment_amount || 0,
        required_evidence: f.required_evidence.split("\n").map((s: string) => s.trim()).filter(Boolean) } });
      onDone();
    } catch (x: any) { setError(x.message); }
  }
  return (
    <form onSubmit={submit} className="space-y-3">
      <Field label="Name"><input className="field" value={f.name} onChange={set("name")} required /></Field>
      <Field label="Description"><textarea className="field" rows={2} value={f.description} onChange={set("description")} /></Field>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Field label="Due date"><input className="field" type="date" value={f.due_date} onChange={set("due_date")} /></Field>
        <Field label="Weight of scope (%)"><input className="field" type="number" value={f.weight_pct} onChange={set("weight_pct")} /></Field>
        <Field label="Scheduled payment"><input className="field" type="number" value={f.payment_amount} onChange={set("payment_amount")} /></Field>
      </div>
      <Field label="Completion criteria"><textarea className="field" rows={2} value={f.completion_criteria} onChange={set("completion_criteria")} /></Field>
      <Field label="Expected deliverables"><input className="field" value={f.deliverables} onChange={set("deliverables")} /></Field>
      <Field label="Required supporting evidence" hint="One item per line, e.g. 'Structural inspection report'"><textarea className="field" rows={3} value={f.required_evidence} onChange={set("required_evidence")} /></Field>
      <ErrorNote error={error} />
      <button className="btn-ink">Add milestone</button>
    </form>
  );
}

// ---------------------------------------------------------------- finance

export function Finance() {
  const { session } = useSession();
  const { p, fin, docs, reload, openRef } = useProject();
  const [mode, setMode] = useState<null | "manual" | "import" | "extract">(null);
  const can = EDITORS.includes(session.role);
  const ms = Object.fromEntries(p.milestones.map((m: any) => [m.id, m.name]));
  const total = (t: string[]) => fin.filter((f) => t.includes(f.record_type)).reduce((n, f) => n + f.amount, 0);

  return (
    <Section title="Financial and procurement records" kicker={`Disbursed ${money(total(["payment", "disbursement"]), p.currency)} · invoiced ${money(total(["invoice"]), p.currency)}`}
      action={can && <div className="flex gap-2">
        <button className="btn-line" onClick={() => setMode("extract")}>Extract from document (AI)</button>
        <button className="btn-line" onClick={() => setMode("import")}>Import CSV / Excel</button>
        <button className="btn-ink" onClick={() => setMode("manual")}>+ Record</button>
      </div>}>
      <div className="card overflow-hidden">
        <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-[13px]">
          <thead className="bg-rule-2 text-left text-[11px] uppercase tracking-wider text-mute">
            <tr>{["ID", "Type", "Date", "Amount", "Milestone", "Reference", "Source", "Method"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {fin.map((f) => {
              const unlinked = ["payment", "disbursement"].includes(f.record_type) && !f.milestone_id;
              return (
                <tr key={f.id} className={cx(unlinked && "bg-high/5")}>
                  <td className="px-3 py-2"><Ref id={f.id} onClick={openRef} /></td>
                  <td className="px-3 py-2">{human(f.record_type)}</td>
                  <td className="px-3 py-2 whitespace-nowrap">{d(f.record_date)}</td>
                  <td className="px-3 py-2 text-right font-semibold tabular-nums">{money(f.amount, p.currency)}</td>
                  <td className="px-3 py-2">{f.milestone_id ? ms[f.milestone_id] : unlinked ? <span className="text-high">none — review</span> : "—"}</td>
                  <td className="px-3 py-2">{f.reference}<div className="text-[11.5px] text-mute">{f.description}</div></td>
                  <td className="px-3 py-2">{f.source_document_id ? <Ref id={f.source_document_id} onClick={openRef} /> : "—"}</td>
                  <td className="px-3 py-2 text-mute">{f.import_method}</td>
                </tr>
              );
            })}
          </tbody>
        </table></div>
        {!fin.length && <div className="p-6"><Empty>No financial records yet.</Empty></div>}
      </div>

      <div className="mt-6">
        <div className="kicker mb-2">Project documents</div>
        <div className="card divide-y divide-rule">
          {docs.filter((x) => x.kind !== "evidence_media").map((x) => (
            <div key={x.id} className="flex items-center gap-3 px-4 py-2 text-[13px]">
              <Ref id={x.id} onClick={openRef} /><span>{x.filename}</span><span className="text-mute">{human(x.kind)}</span>
              <span className="ml-auto text-[11.5px] text-mute">{dt(x.uploaded_at)}</span>
            </div>
          ))}
        </div>
        {can && <DocUpload onDone={reload} />}
      </div>

      {mode === "manual" && <Modal title="Add financial record" onClose={() => setMode(null)}><FinForm onDone={async () => { setMode(null); await reload(); }} /></Modal>}
      {mode === "import" && <Modal title="Import financial records" onClose={() => setMode(null)}><ImportForm onDone={reload} /></Modal>}
      {mode === "extract" && <Modal title="Extract records from a document" onClose={() => setMode(null)} wide><Extractor onDone={reload} /></Modal>}
    </Section>
  );
}

function FinForm({ initial, onDone }: { initial?: any; onDone: () => void }) {
  const { p } = useProject();
  const [f, setF] = useState<any>({ record_type: "payment", amount: "", record_date: "", reference: "", description: "", milestone_id: "", source_document_id: "", ...initial });
  const [error, setError] = useState<string | null>(null);
  const [gate, setGate] = useState<any>(null);
  const [override, setOverride] = useState("");
  const set = (k: string) => (e: any) => { setGate(null); setF({ ...f, [k]: e.target.value }); };
  const isPay = ["payment", "disbursement"].includes(f.record_type);
  const row = p.state.release_gate?.milestones.find((r: any) => r.milestone_id === f.milestone_id);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api(`/api/projects/${p.id}/financial-records`, { body: { ...f, amount: +f.amount, record_date: f.record_date || null, milestone_id: f.milestone_id || null,
        source_document_id: f.source_document_id || null, import_method: initial ? "document" : "manual", override_reason: gate ? override : "" } });
      onDone();
    } catch (x: any) {
      if (x.detail?.code === "payment_gate") setGate(x.detail);
      else setError(x.message);
    }
  }
  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <Field label="Type"><select className="field" value={f.record_type} onChange={set("record_type")}>
          {["budget_approval", "contract_award", "payment", "disbursement", "variation_order", "invoice", "completion_certificate"].map((t) => <option key={t} value={t}>{human(t)}</option>)}
        </select></Field>
        <Field label="Amount"><input className="field" type="number" value={f.amount} onChange={set("amount")} required /></Field>
        <Field label="Date"><input className="field" type="date" value={f.record_date} onChange={set("record_date")} /></Field>
        <Field label="Reference"><input className="field" value={f.reference} onChange={set("reference")} /></Field>
      </div>
      <Field label="Milestone"><select className="field" value={f.milestone_id} onChange={set("milestone_id")}>
        <option value="">— not linked —</option>
        {p.milestones.map((m: any) => <option key={m.id} value={m.id}>{m.seq}. {m.name}</option>)}
      </select></Field>
      <Field label="Description"><input className="field" value={f.description} onChange={set("description")} /></Field>
      {isPay && (
        <div className="rounded-[3px] border border-rule bg-paper px-3 py-2 text-[12.5px]">
          <span className="kicker mr-2">Release gate</span>
          {!f.milestone_id ? <span className="text-high">Unlinked payments are not evidence-backed.</span>
            : row ? <span>Evidence supports releasing <b className="text-verified">{money(row.recommended_release, p.currency)}</b> against this milestone ({human(row.status)}). {row.reason}</span>
            : null}
        </div>
      )}
      {gate && (
        <div className="rounded-[3px] border border-critical/40 bg-critical/5 p-3 text-[13px]">
          <div className="font-semibold text-critical">Payment held by the release gate</div>
          <p className="mt-1">{gate.message}</p>
          <Field label="Override reason (recorded in the audit trail)">
            <textarea className="field mt-1" rows={2} value={override} onChange={(e) => setOverride(e.target.value)} required />
          </Field>
        </div>
      )}
      <ErrorNote error={error} />
      <button className="btn-ink">{gate ? "Record with override" : "Save record"}</button>
    </form>
  );
}

function ImportForm({ onDone }: { onDone: () => void }) {
  const { p } = useProject();
  const [res, setRes] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  async function upload(file: File) {
    const form = new FormData();
    form.append("file", file);
    try { setRes(await api(`/api/projects/${p.id}/financial-records/import`, { form })); onDone(); } catch (x: any) { setError(x.message); }
  }
  return (
    <div className="space-y-3 text-[13px]">
      <p>Columns: <code className="id">record_type, amount, record_date, reference, description, milestone</code>. Milestone may be its number or ID. The uploaded file is kept as the source document for every row.</p>
      <input className="field" type="file" accept=".csv,.xlsx" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
      <ErrorNote error={error} />
      {res && <div className="rounded-[3px] border border-rule bg-paper p-3">Imported {res.created.length} record(s).{res.errors.length > 0 && <ul className="mt-1 text-critical">{res.errors.map((e: any) => <li key={e.row}>Row {e.row}: {e.error}</li>)}</ul>}</div>}
    </div>
  );
}

function DocUpload({ onDone }: { onDone: () => void }) {
  const { p } = useProject();
  const [kind, setKind] = useState("contract");
  const [error, setError] = useState<string | null>(null);
  async function upload(file: File) {
    const form = new FormData();
    form.append("kind", kind);
    form.append("file", file);
    try { await api(`/api/projects/${p.id}/documents`, { form }); onDone(); } catch (x: any) { setError(x.message); }
  }
  return (
    <div className="mt-3 flex items-center gap-2">
      <select className="field !w-56" value={kind} onChange={(e) => setKind(e.target.value)}>
        {["contract", "invoice", "payment_record", "variation_order", "inspection_report", "completion_certificate", "handover_certificate", "other"].map((k) => <option key={k} value={k}>{human(k)}</option>)}
      </select>
      <input className="field" type="file" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
      <ErrorNote error={error} />
    </div>
  );
}

function Extractor({ onDone }: { onDone: () => void }) {
  const { p, docs, reload } = useProject();
  const [docId, setDocId] = useState("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [accept, setAccept] = useState<any>(null);
  const candidates = docs.filter((x) => x.kind !== "evidence_media" && x.kind !== "financial_import");

  async function run() {
    setBusy(true); setError(null);
    try { setRes(await api(`/api/documents/${docId}/extract`, { method: "POST" })); await reload(); } catch (x: any) { setError(x.message); } finally { setBusy(false); }
  }
  return (
    <div className="space-y-3 text-[13px]">
      <div className="flex gap-2">
        <select className="field" value={docId} onChange={(e) => { setDocId(e.target.value); setRes(docs.find((x) => x.id === e.target.value)?.extraction || null); }}>
          <option value="">Choose a document…</option>
          {candidates.map((x) => <option key={x.id} value={x.id}>{x.filename} ({human(x.kind)})</option>)}
        </select>
        <button className="btn-ink" disabled={!docId || busy} onClick={run}>{busy ? "Extracting…" : "Extract"}</button>
      </div>
      <ErrorNote error={error} />
      {res && (
        <div className="space-y-3">
          <div className="rounded-[3px] border-l-2 border-claim bg-claim-soft/50 px-3 py-2 text-[12px]">{res._label}</div>
          <div className="kicker">Extracted fields · {res.document_type}</div>
          <div className="divide-y divide-rule rounded-[3px] border border-rule">
            {res.fields.map((f: any, i: number) => (
              <div key={i} className="grid gap-1 px-3 py-1.5 sm:grid-cols-[170px_1fr_1.4fr] sm:gap-3">
                <span className="text-mute">{f.name}</span><b>{f.value}</b><span className="text-[11.5px] text-mute">p.{f.page}: “{f.quote}”</span>
              </div>
            ))}
          </div>
          {res.suggested_financial_records.length > 0 && <>
            <div className="kicker">Suggested financial records — confirm each before it becomes a record</div>
            {res.suggested_financial_records.map((s: any, i: number) => (
              <div key={i} className="flex items-center gap-3 rounded-[3px] border border-rule px-3 py-2">
                <span className="w-32">{human(s.record_type)}</span><b className="w-36 tabular-nums">{money(s.amount, p.currency)}</b>
                <span className="flex-1 text-[12px] text-mute">{s.description} · p.{s.page} “{s.quote}”</span>
                <button className="btn-line" onClick={() => setAccept({ ...s, source_document_id: docId })}>Review &amp; add</button>
              </div>
            ))}
          </>}
        </div>
      )}
      {accept && <Modal title="Confirm financial record" onClose={() => setAccept(null)}>
        <FinForm initial={{ record_type: accept.record_type, amount: accept.amount, record_date: accept.record_date, reference: accept.reference, description: accept.description, source_document_id: accept.source_document_id, milestone_id: "" }}
          onDone={() => { setAccept(null); onDone(); }} />
      </Modal>}
    </div>
  );
}

// ---------------------------------------------------------------- evidence

export function EvidenceTab() {
  const { p, evidence, reload, openRef } = useProject();
  const { session } = useSession();
  const [adding, setAdding] = useState(false);
  const [filter, setFilter] = useState("all");
  const ms = Object.fromEntries(p.milestones.map((m: any) => [m.id, `${m.seq}. ${m.name}`]));
  const rows = evidence.filter((e) => filter === "all" || e.kind === filter);
  const canSubmit = kindsFor(session.role, session.org.id, p).length > 0;

  return (
    <Section title="Evidence" hint="Every photo, inspection and document, with who sent it, when, and where it was taken."
      action={<div className="flex gap-2">
        <select className="field !w-52" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="all">All submissions</option><option value="contractor_report">Contractor claims</option>
          <option value="field_inspection">Independent inspections</option><option value="beneficiary_feedback">Beneficiary feedback</option>
        </select>
        {canSubmit && <button className="btn-ink" onClick={() => setAdding(true)}>+ Submit evidence</button>}
      </div>}>
      <div className="card divide-y divide-rule">
        {rows.map((e) => (
          <button key={e.id} onClick={() => openRef(e.id)} className="grid w-full items-center gap-1.5 px-4 md:grid-cols-[110px_170px_1fr_120px_130px_120px] md:gap-3 py-2.5 text-left text-[13px] hover:bg-paper">
            <span className="id">{e.id}</span>
            <Kind k={e.kind} />
            <span className="min-w-0"><span className="font-medium">{ms[e.milestone_id] || "Project-level"}</span><span className="block truncate text-[12px] text-mute">{e.description}</span></span>
            <span className="tabular-nums">{e.claimed_pct != null ? <span className="text-claim">claims {pct(e.claimed_pct)}</span> : e.observed_pct != null ? <span className="text-observed">observed {pct(e.observed_pct)}</span> : "—"}
              <span className="block text-[11.5px] text-mute">{e.files.length} file(s)</span></span>
            <span className={cx("text-[12px]", e.distance_from_site_m > 1000 ? "font-semibold text-high" : "text-mute")}>
              {e.distance_from_site_m != null ? `${Math.round(e.distance_from_site_m).toLocaleString()} m from site` : "no location"}
              <span className="block font-normal text-mute">{e.submitter_org}</span></span>
            <span><Status s={e.status} /></span>
          </button>
        ))}
        {!rows.length && <div className="p-6"><Empty>No evidence submitted.</Empty></div>}
      </div>
      {adding && <Modal title="Submit evidence" onClose={() => { setAdding(false); reload(); }}><EvidenceForm project={p} milestones={p.milestones} onDone={() => reload()} /></Modal>}
    </Section>
  );
}
