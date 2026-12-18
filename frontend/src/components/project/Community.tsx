"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useSession } from "@/components/Shell";
import { cx, Empty, ErrorNote, Ref, Section } from "@/components/ui";
import { api, blobUrl, download, dt } from "@/lib/api";
import { useProject } from "./ctx";

function Photo({ id }: { id: string }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let u: string | null = null;
    blobUrl(`/api/community-reports/${id}/photo`).then((x) => { u = x; setSrc(x); }).catch(() => {});
    return () => { if (u) URL.revokeObjectURL(u); };
  }, [id]);
  // eslint-disable-next-line @next/next/no-img-element
  return src ? <img src={src} alt="Photo sent with the report" className="mt-2 max-h-[220px] rounded-[3px] border border-rule" /> : null;
}

const CHANNEL: Record<string, [string, string]> = {
  whatsapp: ["WhatsApp", "bg-[#1f7a4d] text-white"], sms: ["SMS", "bg-observed text-white"], web: ["Site page", "bg-rule-2 text-ink-2"],
};

/** Demo only: send a message as a resident's phone would, through the real WhatsApp/SMS intake path. */
function SimulateMessage({ refCode, onSent }: { refCode: string; onSent: () => void }) {
  const [channel, setChannel] = useState("whatsapp");
  const [body, setBody] = useState("Dem don pack their tools since last week. Nobody dey site, roof never reach.");
  const [reply, setReply] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { p } = useProject();
  async function send() {
    setBusy(true);
    try {
      const r = await api(`/api/projects/${p.id}/simulate-message`, { body: { channel, body } });
      setReply(r.reply);
      onSent();
    } catch (e: any) { setReply(e.message); } finally { setBusy(false); }
  }
  return (
    <div className="card mt-4 p-4" data-tour="phone">
      <div className="kicker">Try it: report from a phone</div>
      <p className="mt-1 text-[13px] text-ink-2">No smartphone needed. A resident sends <b>{refCode}</b> and what they saw by WhatsApp or SMS. This demo sends one through the same intake as the real number.</p>
      <div className="mt-2 flex gap-2">
        {["whatsapp", "sms"].map((c) => (
          <button key={c} onClick={() => setChannel(c)} className={cx("rounded-full border px-2.5 py-0.5 text-[12.5px]", channel === c ? "border-ink bg-ink text-paper" : "border-rule")}>{CHANNEL[c][0]}</button>
        ))}
      </div>
      <div className="mt-2 rounded-[10px] bg-[#e7f6ea] p-2.5 text-[13.5px]">
        <span className="font-semibold">{refCode}</span>
        <textarea className="mt-1 w-full resize-none rounded-[6px] border border-rule bg-white p-2 text-[13.5px]" rows={3} value={body} onChange={(e) => setBody(e.target.value)} />
      </div>
      <button className="btn-ink mt-2 w-full" disabled={busy || body.trim().length < 5} onClick={send}>{busy ? "Sending…" : `Send by ${CHANNEL[channel][0]}`}</button>
      {reply && <p className="mt-2 rounded-[10px] bg-paper p-2.5 text-[12.5px]"><b>Automatic reply to the resident:</b> {reply}</p>}
    </div>
  );
}

const TONE: Record<string, string> = { new: "bg-claim text-white", accepted: "bg-verified text-white", dismissed: "bg-rule-2 text-ink-2" };

export default function Community() {
  const { p, reload, openRef } = useProject();
  const { session } = useSession();
  const [page, setPage] = useState<{ enabled: boolean; ref: string } | null>(null);
  const [data, setData] = useState<{ can_triage: boolean; reports: any[] } | null>(null);
  const [draft, setDraft] = useState<Record<string, { notes: string; milestone_id: string }>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [pg, rs] = await Promise.all([api(`/api/projects/${p.id}/public-page`), api(`/api/projects/${p.id}/community-reports`)]);
    setPage(pg);
    setData(rs);
  }, [p.id]);
  useEffect(() => { load().catch((e) => setError(e.message)); }, [load]);

  const canPublish = ["org_admin", "portfolio_manager"].includes(session.role) && [p.owner_org_id, p.funder_org_id].includes(session.org.id);
  const publicUrl = typeof window !== "undefined" && page ? `${window.location.origin}/p/${page.ref}` : "";

  async function toggle() {
    setBusy("page");
    try { setPage(await api(`/api/projects/${p.id}/public-page`, { body: { enabled: !page?.enabled } })); }
    catch (e: any) { setError(e.message); } finally { setBusy(null); }
  }

  async function triage(id: string, action: "accept" | "dismiss") {
    const dft = draft[id] || { notes: "", milestone_id: "" };
    setBusy(id);
    setError(null);
    try {
      await api(`/api/community-reports/${id}/triage`, { body: { action, notes: dft.notes, milestone_id: dft.milestone_id || null } });
      await Promise.all([load(), reload()]);
    } catch (e: any) { setError(e.message); } finally { setBusy(null); }
  }

  const set = (id: string, patch: Partial<{ notes: string; milestone_id: string }>) =>
    setDraft((d) => ({ ...d, [id]: { ...{ notes: "", milestone_id: "" }, ...d[id], ...patch } }));

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_340px]">
      <Section title="Community reports" hint="Sent by people living near the site through the QR sign. A report counts as evidence only after an independent reviewer accepts it.">
        <ErrorNote error={error} />
        {!data ? <div className="text-mute">Loading…</div> : !data.reports.length ? (
          <Empty>No reports yet. Publish the site page and put the QR sign up at the site so people nearby can report what they see.</Empty>
        ) : (
          <div className="space-y-3">
            {data.reports.map((r) => (
              <div key={r.id} className="card p-4">
                <div className="flex flex-wrap items-center gap-2 text-[12px] text-mute">
                  <span className={cx("rounded-[2px] px-1.5 py-0.5 text-[10.5px] font-semibold uppercase tracking-wide", TONE[r.status])}>{r.status === "new" ? "Awaiting review" : r.status}</span>
                  <span className={cx("rounded-[2px] px-1.5 py-0.5 text-[10.5px] font-semibold", (CHANNEL[r.channel] || CHANNEL.web)[1])}>{(CHANNEL[r.channel] || CHANNEL.web)[0]}</span>
                  <span className="id">{r.id}</span>
                  <span className="font-medium text-ink-2">{r.category_label}</span>
                  <span>{dt(r.received_at)}</span>
                  <span>· {r.reporter}{r.contact ? ` · ${r.contact}` : ""}</span>
                  {r.distance_from_site_m != null && <span>· sent {r.distance_from_site_m < 1000 ? `${r.distance_from_site_m} m` : `${(r.distance_from_site_m / 1000).toFixed(1)} km`} from the site</span>}
                </div>
                <p className="mt-2 text-[14px] leading-relaxed">“{r.message}”</p>
                {r.has_photo && <Photo id={r.id} />}
                {r.status !== "new" && (
                  <div className="mt-2 text-[12.5px] text-mute">
                    {r.status === "accepted" ? "Accepted" : "Dismissed"} by {r.triaged_by}{r.triage_notes ? `: ${r.triage_notes}` : ""}
                    {r.evidence_id && <> · became evidence <Ref id={r.evidence_id} onClick={openRef} /></>}
                  </div>
                )}
                {r.status === "new" && data.can_triage && (
                  <div className="mt-3 grid gap-2 border-t border-rule pt-3 sm:grid-cols-[1fr_200px_auto]">
                    <input className="field" placeholder="Reviewer notes (required to dismiss)" value={draft[r.id]?.notes || ""}
                      onChange={(e) => set(r.id, { notes: e.target.value })} />
                    <select className="field" value={draft[r.id]?.milestone_id || ""} onChange={(e) => set(r.id, { milestone_id: e.target.value })}>
                      <option value="">Link to milestone (optional)</option>
                      {p.milestones.map((m: any) => <option key={m.id} value={m.id}>{m.seq}. {m.name}</option>)}
                    </select>
                    <div className="flex gap-2">
                      <button className="btn-ink" disabled={busy === r.id} onClick={() => triage(r.id, "accept")}>Accept as evidence</button>
                      <button className="btn-line" disabled={busy === r.id} onClick={() => triage(r.id, "dismiss")}>Dismiss</button>
                    </div>
                  </div>
                )}
                {r.status === "new" && !data.can_triage && (
                  <div className="mt-2 text-[12px] text-mute">Reviewed by the independent monitor or assurance team, not the delivery organisations.</div>
                )}
              </div>
            ))}
          </div>
        )}
      </Section>

      <div>
        <Section title="Public site page" kicker="Transparency for the community">
          <div className="card space-y-3 p-4 text-[13.5px]">
            <p className="text-ink-2">Anyone near the site can see what was paid, the reported, observed and verified progress, and report what they see. No personal data or evidence files are shown.</p>
            <div className="flex items-center gap-2">
              <span className={cx("h-2 w-2 rounded-full", page?.enabled ? "bg-verified" : "bg-rule-2")} />
              <span className="font-medium">{!page ? "Checking…" : page.enabled ? "Published" : "Not published"}</span>
              {canPublish && page && (
                <button className="btn-line ml-auto" disabled={busy === "page"} onClick={toggle}>{page.enabled ? "Unpublish" : "Publish"}</button>
              )}
            </div>
            {page?.enabled && (
              <>
                <Link href={`/p/${page.ref}`} target="_blank" className="block break-all text-observed underline">{publicUrl}</Link>
                <button className="btn-ink w-full" onClick={() => download(`/api/projects/${p.id}/site-sign.pdf`, `${p.ref}-site-sign.pdf`)}>
                  Download QR site sign (PDF)
                </button>
                <p className="text-[12px] text-mute">Print it A4 or larger and post it at the site entrance and the community notice board.</p>
              </>
            )}
            {!canPublish && page && !page.enabled && <p className="text-[12px] text-mute">The project owner or funder can publish it.</p>}
          </div>
          {page?.enabled && session.user.email.endsWith(".demo") && <SimulateMessage refCode={page.ref} onSent={() => { load(); reload(); }} />}
        </Section>
      </div>
    </div>
  );
}
