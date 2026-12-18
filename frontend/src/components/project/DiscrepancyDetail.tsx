"use client";

import { useEffect, useState } from "react";
import { api, dt, human } from "@/lib/api";
import { useSession } from "../Shell";
import { ErrorNote, Field, Ref, Severity, Status } from "../ui";
import { useProject } from "./ctx";

export default function DiscrepancyDetail({ d }: { d: any }) {
  const { session } = useSession();
  const { p, reload, openRef } = useProject();
  const [reviewers, setReviewers] = useState<any[]>([]);
  const [assign, setAssign] = useState(d.assigned_to || "");
  const [status, setStatus] = useState(d.status);
  const [notes, setNotes] = useState(d.resolution_notes || "");
  const [sev, setSev] = useState(d.severity);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const can = ["verifier", "portfolio_manager", "org_admin"].includes(session.role);

  useEffect(() => { api(`/api/projects/${p.id}/reviewers`).then(setReviewers); }, [p.id]);

  async function save() {
    setError(null);
    setSaved(false);
    const body: any = {};
    if (assign && assign !== d.assigned_to) body.assigned_to = assign;
    if (status !== d.status) body.status = status;
    if (sev !== d.severity) body.severity = sev;
    if (notes !== d.resolution_notes) body.resolution_notes = notes;
    try {
      await api(`/api/discrepancies/${d.id}`, { method: "PATCH", body });
      setSaved(true);
      await reload();
    } catch (e: any) {
      setError(e.message);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2"><Severity s={d.severity} /><Status s={d.status} /><span className="text-[12px] text-mute">{human(d.category)} · detected {dt(d.created_at)}</span></div>
      <h3 className="font-serif text-[18px] font-semibold leading-snug">{d.title}</h3>
      <p className="text-[13.5px] leading-relaxed">{d.description}</p>
      <div className="grid grid-cols-2 gap-3 text-[12.5px]">
        <div className="rounded-[3px] border border-rule bg-paper p-3">
          <div className="kicker mb-1">Detection method</div>
          <div className="id">{d.detection_method}</div>
          <div className="kicker mt-2 mb-1">Severity basis</div>
          <div>{d.severity_basis}</div>
        </div>
        <div className="rounded-[3px] border border-rule bg-paper p-3">
          <div className="kicker mb-1">Supporting records</div>
          <div className="flex flex-wrap gap-1">{d.evidence_refs.filter(Boolean).map((r: string) => <Ref key={r} id={r} onClick={openRef} />)}</div>
          {d.assignee && <><div className="kicker mt-2 mb-1">Assigned reviewer</div><div>{d.assignee}</div></>}
        </div>
      </div>

      {can ? (
        <div className="rounded-[4px] border-2 border-ink/80 bg-paper p-4">
          <div className="kicker mb-2 !text-ink">Investigation</div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Field label="Assign independent reviewer">
              <select className="field" value={assign} onChange={(e) => setAssign(e.target.value)}>
                <option value="">—</option>
                {reviewers.map((r) => <option key={r.user_id} value={r.user_id}>{r.name} · {r.org}</option>)}
              </select>
            </Field>
            <Field label="Status">
              <select className="field" value={status} onChange={(e) => setStatus(e.target.value)}>
                {["open", "under_investigation", "further_inspection", "resolved", "dismissed"].map((s) => <option key={s} value={s}>{human(s)}</option>)}
              </select>
            </Field>
            <Field label="Severity (reviewer assessment)">
              <select className="field" value={sev} onChange={(e) => setSev(e.target.value)}>
                {["low", "medium", "high", "critical"].map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </Field>
          </div>
          <div className="mt-3"><Field label="Resolution / investigation notes"><textarea className="field" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field></div>
          <div className="mt-3 flex items-center gap-3">
            <button className="btn-ink" onClick={save}>Save</button>
            {saved && <span className="text-[12.5px] text-verified">Saved and recorded in the audit trail.</span>}
          </div>
          <div className="mt-2"><ErrorNote error={error} /></div>
        </div>
      ) : d.resolution_notes && <div className="text-[13px]"><b>Resolution:</b> {d.resolution_notes}</div>}
    </div>
  );
}
