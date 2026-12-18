"use client";

import { useCallback, useEffect, useState } from "react";
import { api, dt, human, pct } from "@/lib/api";
import { useSession } from "./Shell";
import { AuthImage, cx, ErrorNote, Field, Kind, Ref, Status } from "./ui";

const CHECKS: [string, string][] = [
  ["belongs_to_project", "Evidence belongs to this project"],
  ["location_matches", "Submitted location corresponds with the project location"],
  ["supports_milestone", "Evidence supports the claimed milestone"],
  ["conflicts_previous", "Evidence conflicts with previous submissions"],
  ["sufficiently_clear", "Evidence is sufficiently clear for assessment"],
  ["physical_inspection_needed", "Additional physical inspection is necessary"],
];

export default function EvidenceDetail({ id, onChanged, onRef }: { id: string; onChanged?: () => void; onRef?: (id: string) => void }) {
  const { session } = useSession();
  const [e, setE] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => api(`/api/evidence/${id}`).then(setE).catch((x) => setError(x.message)), [id]);
  useEffect(() => { load(); }, [load]);

  if (!e) return <div className="text-mute">{error || "Loading…"}</div>;
  const ai = e.ai_observations;
  const reviewable = ["verifier", "portfolio_manager"].includes(session.role) && e.submitter_org_id !== session.org.id;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="id text-[13px] font-medium">{e.id}</span><Kind k={e.kind} /><Status s={e.status} />
        <span className="text-[12.5px] text-mute">by {e.submitter} · {e.submitter_org} · {dt(e.submitted_at)}</span>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1.3fr_1fr]">
        <div>
          {e.files.length ? (
            <div className="grid grid-cols-2 gap-2">
              {e.files.map((f: any) => f.mime.startsWith("image/") ? (
                <figure key={f.id}>
                  <AuthImage documentId={f.document_id} className="aspect-[3/2] w-full rounded-[3px] border border-rule object-cover" />
                  <figcaption className="mt-1 text-[11px] text-mute"><span className="id">{f.document_id}</span> · sha256 {f.sha256.slice(0, 12)}…</figcaption>
                </figure>
              ) : <div key={f.id} className="rounded border border-rule p-3 text-[12px]">{f.filename} <span className="id">{f.document_id}</span></div>)}
            </div>
          ) : <div className="rounded-[3px] border border-dashed border-rule p-6 text-center text-mute">No media attached</div>}
          <p className="mt-3 whitespace-pre-wrap text-[13.5px] leading-relaxed">{e.description}</p>
        </div>

        <div className="space-y-3 text-[12.5px]">
          <Layer title="User-entered" tone="border-ink-2">
            {e.claimed_pct != null && <Row k="Claimed completion" v={<b className="text-claim">{pct(e.claimed_pct)}</b>} />}
            {e.observed_pct != null && <Row k="Observed completion" v={<b className="text-observed">{pct(e.observed_pct)}</b>} />}
            <Row k="Coordinates" v={e.lat != null ? `${e.lat.toFixed(5)}, ${e.lng.toFixed(5)}` : "not provided"} />
            <Row k="Device time" v={dt(e.captured_at)} />
            <Row k="Provides" v={e.satisfies.join("; ") || "—"} />
          </Layer>
          <Layer title="Server-recorded" tone="border-observed">
            <Row k="Received" v={dt(e.submitted_at)} />
            <Row k="Distance from site" v={e.distance_from_site_m != null ? <span className={e.distance_from_site_m > 1000 ? "font-semibold text-high" : ""}>{Math.round(e.distance_from_site_m).toLocaleString()} m</span> : "—"} />
          </Layer>
          <Layer title="Extracted metadata" tone="border-mute">
            {e.files.map((f: any) => <Row key={f.id} k={f.document_id} v={f.exif ? Object.entries(f.exif).map(([k, v]) => `${k}: ${v}`).join(" · ") : "no EXIF"} />)}
            {!e.files.length && <span className="text-mute">—</span>}
          </Layer>
          <Layer title="AI-generated observation · unverified" tone="border-claim">
            {ai?.assessment ? (
              <>
                <div><span className={cx("font-semibold", ai.assessment === "does_not_support" ? "text-high" : ai.assessment === "supports" ? "text-verified" : "text-medium")}>{human(ai.assessment)}</span> · stage: {ai.estimated_stage} · image: {ai.image_quality}</div>
                <p className="mt-1">{ai.summary}</p>
                {ai.suggested_reviewer_checks?.length > 0 && <ul className="mt-1 list-disc pl-4 text-mute">{ai.suggested_reviewer_checks.map((c: string) => <li key={c}>{c}</li>)}</ul>}
              </>
            ) : <span className="text-mute">{ai?.error ? `Unavailable: ${ai.error}` : "Not assessed (no images, or AI not configured)."}</span>}
          </Layer>
        </div>
      </div>

      {e.related?.length > 0 && (
        <div>
          <div className="kicker mb-1.5">Other submissions on this milestone</div>
          <div className="divide-y divide-rule rounded-[3px] border border-rule">
            {e.related.map((r: any) => (
              <div key={r.id} className="flex items-center gap-3 px-3 py-1.5 text-[12.5px]">
                <Ref id={r.id} onClick={onRef} /><Kind k={r.kind} />
                <span>{r.claimed_pct != null ? `claims ${pct(r.claimed_pct)}` : r.observed_pct != null ? `observed ${pct(r.observed_pct)}` : ""}</span>
                <span className="text-mute">{r.submitter_org} · {dt(r.submitted_at)}</span>
                <span className="ml-auto"><Status s={r.status} /></span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div>
        <div className="kicker mb-1.5">Human verification decisions</div>
        {e.decisions.length ? e.decisions.map((d: any) => (
          <div key={d.id} className="mb-1.5 rounded-[3px] border border-rule bg-paper px-3 py-2 text-[12.5px]">
            <div className="flex items-center gap-2"><span className="id">{d.id}</span><Status s={d.decision} /><b>{d.reviewer}</b><span className="text-mute">{dt(d.created_at)}</span>
              {d.verified_pct != null && <span className="ml-auto text-verified">verified {pct(d.verified_pct)}</span>}</div>
            {d.notes && <p className="mt-1">{d.notes}</p>}
            <div className="mt-1 flex flex-wrap gap-x-3 text-[11.5px] text-mute">
              {CHECKS.filter(([k]) => k in d.checks).map(([k, l]) => <span key={k}>{d.checks[k] ? "✓" : "✗"} {l}</span>)}
            </div>
          </div>
        )) : <div className="text-[12.5px] text-mute">No decision yet.</div>}
      </div>

      {reviewable && <DecisionForm e={e} onDone={() => { load(); onChanged?.(); }} />}
      {!reviewable && e.submitter_org_id === session.org.id && (
        <div className="text-[12px] text-mute">Your organisation submitted this evidence, so it must be verified by someone independent.</div>
      )}
    </div>
  );
}

function Layer({ title, tone, children }: { title: string; tone: string; children: React.ReactNode }) {
  return (
    <div className={cx("border-l-2 pl-3", tone)}>
      <div className="kicker mb-1">{title}</div>
      <div className="space-y-0.5">{children}</div>
    </div>
  );
}
const Row = ({ k, v }: { k: string; v: React.ReactNode }) => (
  <div className="flex gap-2"><span className="w-[118px] shrink-0 text-mute">{k}</span><span className="min-w-0 break-words">{v}</span></div>
);

function DecisionForm({ e, onDone }: { e: any; onDone: () => void }) {
  const [checks, setChecks] = useState<Record<string, boolean>>({
    belongs_to_project: true, location_matches: (e.distance_from_site_m ?? 0) <= 1000, supports_milestone: false,
    conflicts_previous: false, sufficiently_clear: true, physical_inspection_needed: false,
  });
  const [decision, setDecision] = useState("verified");
  const [vp, setVp] = useState<string>(String(e.observed_pct ?? e.claimed_pct ?? ""));
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function submit(ev: React.FormEvent) {
    ev.preventDefault();
    setError(null);
    try {
      await api(`/api/evidence/${e.id}/decisions`, { body: { decision, checks, notes, verified_pct: decision === "verified" && vp !== "" ? Number(vp) : null } });
      onDone();
    } catch (x: any) {
      setError(x.message);
    }
  }

  return (
    <form onSubmit={submit} className="rounded-[4px] border-2 border-ink/80 bg-paper p-4">
      <div className="kicker mb-2 !text-ink">Record a verification decision</div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-1">
        {CHECKS.map(([k, l]) => (
          <label key={k} className="flex items-center gap-2 text-[12.5px]">
            <input type="checkbox" checked={!!checks[k]} onChange={(x) => setChecks({ ...checks, [k]: x.target.checked })} />{l}
          </label>
        ))}
      </div>
      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-[1fr_140px]">
        <Field label="Decision">
          <select className="field" value={decision} onChange={(x) => setDecision(x.target.value)}>
            {["verified", "under_review", "requires_additional_evidence", "disputed", "rejected"].map((s) => <option key={s} value={s}>{human(s)}</option>)}
          </select>
        </Field>
        <Field label="Verified %"><input className="field" type="number" min={0} max={100} value={vp} onChange={(x) => setVp(x.target.value)} disabled={decision !== "verified"} /></Field>
      </div>
      <div className="mt-3"><Field label="Notes (required unless verifying)"><textarea className="field" rows={2} value={notes} onChange={(x) => setNotes(x.target.value)} /></Field></div>
      <div className="mt-3 flex items-center gap-3">
        <button className="btn-ink">Record decision</button>
        <span className="text-[11.5px] text-mute">Recorded against your name in the audit trail. Only people can issue verification decisions.</span>
      </div>
      <div className="mt-2"><ErrorNote error={error} /></div>
    </form>
  );
}
