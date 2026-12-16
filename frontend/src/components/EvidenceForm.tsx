"use client";

import { useEffect, useMemo, useState } from "react";
import VoiceNote from "./VoiceNote";
import { enqueue, newSubmissionId, sendItem } from "@/lib/outbox";
import { ApiError } from "@/lib/api";
import { useSession } from "./Shell";
import { ErrorNote, Field, Severity } from "./ui";

type Props = { project: any; milestones: any[]; defaultMilestone?: string; onDone?: (result: any) => void };

export function kindsFor(role: string, orgId: string, project: any): [string, string][] {
  const delivery = [project.contractor_org_id, project.implementer_org_id].includes(orgId);
  const k: [string, string][] = [];
  if (["project_manager", "org_admin"].includes(role) && delivery) k.push(["contractor_report", "Progress report (claim)"]);
  if (["field_officer", "verifier"].includes(role) && !delivery) k.push(["field_inspection", "Independent field inspection"]);
  if (role !== "viewer") k.push(["beneficiary_feedback", "Beneficiary feedback"]);
  return k;
}

export default function EvidenceForm({ project, milestones, defaultMilestone, onDone }: Props) {
  const { session } = useSession();
  const kinds = kindsFor(session.role, session.org.id, project);
  const [kind, setKind] = useState(kinds[0]?.[0] || "beneficiary_feedback");
  const [mid, setMid] = useState(defaultMilestone || milestones[0]?.id || "");
  const [pctV, setPct] = useState("");
  const [desc, setDesc] = useState("");
  const [sat, setSat] = useState<string[]>([]);
  const [files, setFiles] = useState<File[]>([]);
  const [gps, setGps] = useState<{ lat: number; lng: number; acc?: number } | null>(null);
  const [gpsMsg, setGpsMsg] = useState<string | null>(null);
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<any>(null);
  const ms = useMemo(() => milestones.find((m) => m.id === mid), [milestones, mid]);

  const changeMid = (m: string, keep: string[] = []) => { setMid(m); setSat(keep); };

  function locate() {
    setGpsMsg("Locating…");
    navigator.geolocation?.getCurrentPosition(
      (p) => { setGps({ lat: +p.coords.latitude.toFixed(6), lng: +p.coords.longitude.toFixed(6), acc: Math.round(p.coords.accuracy) }); setGpsMsg(null); },
      (e) => setGpsMsg(`Location unavailable (${e.message}). Enter coordinates manually.`),
      { enableHighAccuracy: true, timeout: 15000 },
    );
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    const meta: any = {
      kind, milestone_id: mid || null, description: desc, satisfies: sat,
      lat: gps?.lat ?? null, lng: gps?.lng ?? null, gps_accuracy_m: gps?.acc ?? null,
      captured_at: new Date().toISOString().slice(0, 19), consent_recorded: consent,
    };
    if (kind === "contractor_report") meta.claimed_pct = Number(pctV);
    if (kind === "field_inspection") meta.observed_pct = pctV === "" ? null : Number(pctV);
    const item = { id: newSubmissionId(), projectId: project.id, projectName: project.name, meta,
                   files: files.map((f) => ({ name: f.name, type: f.type, blob: f as Blob })), attempts: 0, createdAt: "" };
    try {
      const r = await sendItem(item);
      setResult(r);
      onDone?.(r);
    } catch (err: any) {
      if (err instanceof ApiError) setError(err.message);
      else {
        await enqueue(item); // network failure: keep it, never lose a capture
        setResult({ queued: true });
      }
    } finally {
      setBusy(false);
    }
  }

  if (result) {
    return (
      <div className="space-y-3">
        {result.queued ? (
          <div className="rounded-[3px] border border-medium/40 bg-medium/10 px-3 py-2 text-[13px]">
            No connection. The submission is saved on this device and will sync automatically (see Field capture → Outbox).
          </div>
        ) : (
          <>
            <div className="rounded-[3px] border border-verified/40 bg-verified-soft px-3 py-2 text-[13px]">
              Recorded as <b className="id">{result.id}</b> at {new Date(result.submitted_at).toLocaleString()}
              {result.distance_from_site_m != null && <> · {Math.round(result.distance_from_site_m)} m from the approved site</>}.
              {result.files?.length > 0 && " AI evidence comparison runs in the background."}
            </div>
            {result.new_discrepancies?.length > 0 && (
              <div className="rounded-[3px] border border-high/30 bg-high/5 p-3">
                <div className="kicker mb-1.5 !text-high">Preliminary checks raised {result.new_discrepancies.length} discrepancy(ies)</div>
                {result.new_discrepancies.map((d: any) => (
                  <div key={d.id} className="flex items-start gap-2 py-0.5 text-[13px]"><Severity s={d.severity} /> {d.title}</div>
                ))}
              </div>
            )}
          </>
        )}
        <button className="btn-line" onClick={() => { setResult(null); setFiles([]); setDesc(""); setPct(""); setSat([]); }}>Submit another</button>
      </div>
    );
  }

  if (!kinds.length) return <div className="text-mute">Your role cannot submit evidence on this project.</div>;

  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <Field label="Submission type">
          <select className="field" value={kind} onChange={(e) => setKind(e.target.value)}>
            {kinds.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
        </Field>
        <Field label="Milestone">
          <select className="field" value={mid} onChange={(e) => changeMid(e.target.value)} required={kind !== "beneficiary_feedback"}>
            {kind === "beneficiary_feedback" && <option value="">— project-level —</option>}
            {milestones.map((m) => <option key={m.id} value={m.id}>{m.seq}. {m.name}</option>)}
          </select>
        </Field>
      </div>
      {kind !== "beneficiary_feedback" && (
        <Field label={kind === "contractor_report" ? "Claimed completion of this milestone (%)" : "Observed completion of this milestone (%)"}
          hint={kind === "contractor_report" ? "Becomes the milestone's reported progress. It stays a claim until independently verified." : "Your independent estimate from what you saw on site."}>
          <input className="field" type="number" min={0} max={100} value={pctV} onChange={(e) => setPct(e.target.value)} required={kind === "contractor_report"} />
        </Field>
      )}
      <VoiceNote projectId={project.id} onDraft={(dr, transcript, audio) => {
        if (dr.milestone_id) changeMid(dr.milestone_id, dr.satisfies);
        else if (dr.satisfies.length) setSat(dr.satisfies);
        if (kind !== "beneficiary_feedback" && dr.observed_pct != null) setPct(String(dr.observed_pct));
        const issues = dr.issues.length ? `\n\nIssues reported: ${dr.issues.join("; ")}.` : "";
        setDesc(`${dr.english_note}${issues}\n\n[Voice note, ${dr.detected_language}. Transcript: "${transcript}"]`);
        setFiles((prev) => [...prev.filter((f) => !f.type.startsWith("audio")), audio]);
      }} />
      <Field label={kind === "field_inspection" ? "Inspection notes" : "Description"}>
        <textarea className="field" rows={desc.length > 200 ? 6 : 3} value={desc} onChange={(e) => setDesc(e.target.value)} required />
      </Field>
      {ms?.required_evidence?.length > 0 && (
        <div>
          <span className="label">This submission provides</span>
          <div className="flex flex-wrap gap-2">
            {ms.required_evidence.map((r: string) => (
              <label key={r} className="flex items-center gap-1.5 rounded-[3px] border border-rule bg-paper px-2 py-1 text-[12.5px]">
                <input type="checkbox" checked={sat.includes(r)} onChange={(e) => setSat(e.target.checked ? [...sat, r] : sat.filter((x) => x !== r))} />{r}
              </label>
            ))}
          </div>
        </div>
      )}
      <Field label="Photographs, video or documents">
        <input className="field" type="file" multiple accept="image/*,video/*,audio/*,application/pdf" capture="environment"
          onChange={(e) => { const add = Array.from(e.target.files || []); setFiles((prev) => [...prev.filter((f) => f.type.startsWith("audio")), ...add]); }} />
        {files.length > 0 && <div className="mt-1 text-[11.5px] text-mute">Attached: {files.map((f) => f.name).join(", ")}</div>}
      </Field>
      <div>
        <span className="label">Location</span>
        <div className="flex items-center gap-2">
          <button type="button" className="btn-line" onClick={locate}>⌖ Use device GPS</button>
          <input className="field !w-32" placeholder="lat" type="number" step="any" value={gps?.lat ?? ""} onChange={(e) => setGps({ lat: +e.target.value, lng: gps?.lng ?? 0 })} />
          <input className="field !w-32" placeholder="lng" type="number" step="any" value={gps?.lng ?? ""} onChange={(e) => setGps({ lat: gps?.lat ?? 0, lng: +e.target.value })} />
          {gps?.acc && <span className="text-[12px] text-mute">±{gps.acc} m</span>}
        </div>
        {gpsMsg && <div className="mt-1 text-[12px] text-mute">{gpsMsg}</div>}
        <div className="mt-1 text-[11.5px] text-mute">If left blank, GPS is read from photo metadata where present. Location is a signal that needs corroboration, not proof.</div>
      </div>
      {kind === "beneficiary_feedback" && (
        <label className="flex items-center gap-2 text-[13px]"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          The beneficiary consented to this feedback being recorded.</label>
      )}
      <ErrorNote error={error} />
      <button className="btn-ink" disabled={busy}>{busy ? "Submitting…" : "Submit evidence"}</button>
    </form>
  );
}
