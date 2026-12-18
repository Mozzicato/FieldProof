"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Empty, ErrorNote } from "@/components/ui";
import { api } from "@/lib/api";
import { TONE, Tone } from "@/lib/verdict";

const CHANNEL: Record<string, string> = { in_app: "In FieldProof", email: "Email", whatsapp: "WhatsApp", webhook: "Team chat (webhook)" };
const STATUS: Record<string, string> = { delivered: "delivered", sent: "sent", sending: "sending…", failed: "failed" };

export default function AlertsPage() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => api("/api/alerts").then(setData).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);

  async function markAll() {
    await api("/api/alerts/all/read", { method: "POST" });
    await load();
    window.dispatchEvent(new Event("fieldproof:alerts"));
  }
  async function open(id: string) {
    await api(`/api/alerts/${id}/read`, { method: "POST" }).catch(() => {});
    window.dispatchEvent(new Event("fieldproof:alerts"));
  }

  const alerts: any[] = data?.alerts || [];
  const ch = data?.channels || {};
  return (
    <div className="mx-auto max-w-[900px] px-4 py-6 md:px-8 md:py-8">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="kicker">Payment risk</div>
          <h1 className="font-serif text-[26px] font-semibold tracking-tight md:text-[30px]">Alerts</h1>
          <p className="mt-1 text-[14px] text-ink-2">You hear about it the moment a project&apos;s call changes, for example when a payment goes out ahead of the evidence and the project turns to <b className="text-critical">Hold</b>.</p>
        </div>
        {data?.unread > 0 && <button className="btn-line" onClick={markAll}>Mark all as read</button>}
      </div>
      <ErrorNote error={error} />

      <div className="card mb-5 flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 text-[13px]">
        <span className="kicker">Delivered by</span>
        {Object.keys(CHANNEL).map((k) => (
          <span key={k} className={ch[k] ? "text-ink" : "text-mute"}>
            <span className={`mr-1.5 inline-block h-2 w-2 rounded-full ${ch[k] ? "bg-verified" : "bg-rule"}`} />{CHANNEL[k]}{!ch[k] && " (not set up)"}
          </span>
        ))}
      </div>

      {data && !alerts.length && <Empty>No alerts yet. When a project&apos;s verdict changes, it appears here.</Empty>}
      <div className="space-y-3">
        {alerts.map((a) => {
          const t = TONE[a.tone as Tone] || TONE.check;
          return (
            <Link key={a.id} href={`/projects/${a.project_id}`} onClick={() => open(a.id)}
              className={`card relative block overflow-hidden px-5 py-4 pl-6 transition hover:border-ink-2 ${a.unread ? "" : "opacity-75"}`}>
              <span className={`absolute inset-y-0 left-0 w-1.5 ${t.bar}`} />
              <div className="flex flex-wrap items-center gap-2">
                <span className={`rounded-[2px] px-1.5 py-0.5 text-[11px] font-bold uppercase tracking-wider ${t.chip}`}>{a.title.split(" · ")[1] || a.tone}</span>
                {a.unread && <span className="rounded-full bg-ink px-1.5 text-[10.5px] font-semibold text-paper">NEW</span>}
                <span className="ml-auto text-[12px] text-mute">{new Date(a.created_at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</span>
              </div>
              <div className="mt-1.5 font-semibold">{a.project_ref} · {a.project_name}</div>
              <p className="mt-0.5 text-[14px] text-ink-2">{a.body}</p>
              <div className="mt-2 text-[12px] text-mute">
                {a.deliveries.map((d: any) => `${CHANNEL[d.channel] || d.channel}: ${STATUS[d.status] || d.status}`).join(" · ")}
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
