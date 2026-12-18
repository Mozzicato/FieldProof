"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Ledger } from "@/components/Ledger";
import { Logo } from "@/components/Shell";
import SiteMap from "@/components/SiteMap";
import { cx } from "@/components/ui";
import { API, d, money, moneyShort, pct } from "@/lib/api";

type Pub = {
  ref: string; name: string; category: string; description: string; location_name: string; lat: number; lng: number;
  is_simulated: boolean; currency: string; funder: string; implementer: string; contractor: string; monitor: string;
  contract_value: number; disbursed: number; disbursed_pct: number; planned_start: string; expected_completion: string;
  expected_beneficiaries: string; objectives: string;
  progress: { reported_pct: number; observed_pct: number; verified_pct: number };
  last_inspection: string | null; open_discrepancies: number; note: string;
  milestones: { seq: number; name: string; due_date: string | null; reported_pct: number; observed_pct: number | null; verified_pct: number | null; inspected_on: string | null }[];
  community_reports: { received: number; accepted: number; awaiting_review: number };
  categories: { key: string; label: string }[];
};

export default function PublicProject() {
  const { ref } = useParams<{ ref: string }>();
  const [p, setP] = useState<Pub | null>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    fetch(`${API}/api/public/projects/${encodeURIComponent(ref)}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then(setP).catch(() => setMissing(true));
  }, [ref]);

  if (missing) return (
    <div className="grid min-h-screen place-items-center p-6 text-center">
      <div><div className="font-serif text-[22px]">No public page for {ref}</div><p className="mt-1 text-mute">The project may not be published, or the code may be wrong.</p></div>
    </div>
  );
  if (!p) return <div className="grid min-h-screen place-items-center text-mute">Loading…</div>;
  const cur = p.currency, pr = p.progress;
  const gap = pr.reported_pct - pr.observed_pct;
  const today = new Date().toISOString().slice(0, 10);
  const late = p.expected_completion && p.expected_completion < today && pr.verified_pct < 100;

  return (
    <div className="min-h-screen">
      <header className="bg-ink text-paper">
        <div className="mx-auto flex max-w-[760px] items-center justify-between px-4 py-3">
          <Link href="/"><Logo small /></Link>
          <span className="text-[11.5px] text-paper/60">Publicly monitored project</span>
        </div>
      </header>
      {p.is_simulated && (
        <div className="bg-claim px-4 py-1.5 text-center text-[11px] font-semibold uppercase tracking-widest text-white">Simulated data · fictional demonstration project</div>
      )}

      <main className="mx-auto max-w-[760px] px-4 py-5">
        <div className="text-[12px] text-mute"><span className="id">{p.ref}</span> · {p.category}</div>
        <h1 className="mt-1 font-serif text-[24px] font-semibold leading-tight md:text-[28px]">{p.name}</h1>
        <div className="mt-1 text-[13px] text-mute">{p.location_name}</div>

        <div className="card mt-4 grid grid-cols-2 divide-x divide-rule">
          <div className="p-4">
            <div className="kicker">Contract value</div>
            <div className="mt-1 font-serif text-[22px] font-semibold">{moneyShort(p.contract_value, cur)}</div>
          </div>
          <div className="p-4">
            <div className="kicker">Paid so far</div>
            <div className="mt-1 font-serif text-[22px] font-semibold">{moneyShort(p.disbursed, cur)}</div>
            <div className="text-[12px] text-mute">{pct(p.disbursed_pct)} of the contract</div>
          </div>
        </div>

        <section className="card mt-4 p-4">
          <div className="kicker">How far along is it?</div>
          <p className="mt-1 text-[14px] leading-relaxed">
            {gap > 0 ? (
              <>The contractor reports <b className="text-claim">{pct(pr.reported_pct)}</b> complete. Independent monitors saw <b className="text-observed">{pct(pr.observed_pct)}</b>, and <b className="text-verified">{pct(pr.verified_pct)}</b> has been checked and confirmed.</>
            ) : (
              <>Reported progress ({pct(pr.reported_pct)}) matches what independent monitors saw; {pct(pr.verified_pct)} is confirmed.</>
            )}
          </p>
          <div className="mt-3"><Ledger reported={pr.reported_pct} observed={pr.observed_pct} verified={pr.verified_pct} paid={p.disbursed_pct} /></div>
          <div className="mt-2 text-[11.5px] text-mute">Dashed line: share of the contract already paid.</div>
          <div className="mt-3 grid grid-cols-2 gap-2 text-[12.5px]">
            <div><span className="text-mute">Last independent inspection</span><div className="font-medium">{p.last_inspection ? d(p.last_inspection) : "None yet"}</div></div>
            <div><span className="text-mute">Expected completion</span><div className={cx("font-medium", late && "text-high")}>{d(p.expected_completion)}{late ? " · overdue" : ""}</div></div>
          </div>
          <p className="mt-3 text-[11.5px] text-mute">{p.note}</p>
        </section>

        <ReportForm p={p} />

        <section className="mt-6">
          <h2 className="font-serif text-[19px] font-semibold">Stages of the work</h2>
          <div className="card mt-2 divide-y divide-rule">
            {p.milestones.map((m) => (
              <div key={m.seq} className="px-4 py-3">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-[13.5px] font-medium">{m.seq}. {m.name}</span>
                  <span className="shrink-0 text-[11.5px] text-mute">due {d(m.due_date)}</span>
                </div>
                <div className="mt-1.5"><Ledger compact reported={m.reported_pct} observed={m.observed_pct} verified={m.verified_pct} /></div>
                <div className="mt-1 text-[11.5px] text-mute">{m.inspected_on ? `Inspected ${d(m.inspected_on)}` : "Not yet inspected"}</div>
              </div>
            ))}
          </div>
        </section>

        <section className="mt-6">
          <h2 className="font-serif text-[19px] font-semibold">Who is responsible</h2>
          <dl className="card mt-2 divide-y divide-rule text-[13px]">
            {[["Funded by", p.funder], ["Implemented by", p.implementer], ["Built by", p.contractor], ["Independently monitored by", p.monitor],
              ["Who it serves", p.expected_beneficiaries], ["Contract value", money(p.contract_value, cur)]].map(([k, v]) => (
              <div key={k} className="grid grid-cols-[140px_1fr] gap-3 px-4 py-2"><dt className="text-mute">{k}</dt><dd>{v || "—"}</dd></div>
            ))}
          </dl>
          {p.lat != null && <div className="mt-3"><SiteMap center={{ lat: p.lat, lng: p.lng }} radius={250} height={220} /></div>}
        </section>

        <footer className="mt-8 border-t border-rule pt-4 text-[12px] text-mute">
          {p.community_reports.received} community report{p.community_reports.received === 1 ? "" : "s"} received · {p.community_reports.accepted} used as evidence · {p.community_reports.awaiting_review} awaiting review.
          <div className="mt-1">FieldProof keeps what the contractor reports, what independent monitors observe and what reviewers confirm apart, so payments follow evidence. <Link href="/" className="underline">About FieldProof</Link></div>
        </footer>
      </main>
    </div>
  );
}

function ReportForm({ p }: { p: Pub }) {
  const [cat, setCat] = useState("");
  const [msg, setMsg] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [loc, setLoc] = useState<{ lat: number; lng: number } | null>(null);
  const [locState, setLocState] = useState<"" | "asking" | "denied">("");
  const [name, setName] = useState("");
  const [contact, setContact] = useState("");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function locate() {
    if (!navigator.geolocation) return setLocState("denied");
    setLocState("asking");
    navigator.geolocation.getCurrentPosition((x) => { setLoc({ lat: x.coords.latitude, lng: x.coords.longitude }); setLocState(""); },
      () => setLocState("denied"), { enableHighAccuracy: true, timeout: 15000 });
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const f = new FormData();
    f.append("message", msg);
    f.append("category", cat || "other");
    if (loc) { f.append("lat", String(loc.lat)); f.append("lng", String(loc.lng)); }
    if (name || contact) { f.append("name", name); f.append("contact", contact); f.append("consent", String(consent)); }
    if (photo) f.append("photo", photo);
    try {
      const r = await fetch(`${API}/api/public/projects/${encodeURIComponent(p.ref)}/reports`, { method: "POST", body: f });
      const j = await r.json();
      if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "Could not send the report");
      setDone(j.id);
    } catch (x: any) { setError(x.message); } finally { setBusy(false); }
  }

  if (done) return (
    <section className="card mt-4 border-verified/40 bg-verified-soft/50 p-4" data-testid="report-sent">
      <div className="font-serif text-[19px] font-semibold text-verified">Thank you, your report was received</div>
      <p className="mt-1 text-[13.5px]">Reference <span className="id font-medium">{done}</span>. The project&apos;s independent monitors review every report; reports that hold up become part of the project&apos;s evidence record.</p>
    </section>
  );

  return (
    <form onSubmit={submit} className="card mt-4 space-y-3 p-4" data-testid="report-form">
      <div>
        <div className="kicker">You live or work nearby?</div>
        <h2 className="font-serif text-[19px] font-semibold">Report what you see</h2>
        <p className="text-[12.5px] text-mute">You can stay anonymous. Independent monitors review every report; the contractor cannot delete it.</p>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {p.categories.map((c) => (
          <button type="button" key={c.key} onClick={() => setCat(c.key)}
            className={cx("rounded-full border px-3 py-1 text-[12.5px]", cat === c.key ? "border-ink bg-ink text-paper" : "border-rule bg-sheet hover:border-ink-2")}>{c.label}</button>
        ))}
      </div>
      <textarea className="field" rows={3} required minLength={5} maxLength={2000} placeholder="What did you see? When? e.g. “No workers on site for three weeks, roof not started.”"
        value={msg} onChange={(e) => setMsg(e.target.value)} />
      <div className="flex flex-wrap gap-2 text-[13px]">
        <label className="btn-line cursor-pointer">
          {photo ? `Photo: ${photo.name.slice(0, 22)}` : "Add a photo"}
          <input type="file" accept="image/*" capture="environment" className="hidden" onChange={(e) => setPhoto(e.target.files?.[0] || null)} />
        </label>
        <button type="button" className="btn-line" onClick={locate} disabled={locState === "asking"}>
          {loc ? "Location added ✓" : locState === "asking" ? "Finding location…" : "Add my location"}
        </button>
        {locState === "denied" && <span className="self-center text-[12px] text-mute">Location unavailable; that is fine.</span>}
      </div>
      <details className="text-[13px]">
        <summary className="cursor-pointer text-mute">Add your name or phone number (optional)</summary>
        <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
          <input className="field" placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} />
          <input className="field" placeholder="Phone or email" value={contact} onChange={(e) => setContact(e.target.value)} />
        </div>
        <label className="mt-2 flex items-start gap-2 text-[12.5px]">
          <input type="checkbox" className="mt-0.5" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          I agree that the project&apos;s monitors may see my name and contact me about this report. They are not shown publicly.
        </label>
      </details>
      {error && <div className="text-[13px] text-critical">{error}</div>}
      <button className="btn-ink w-full py-2" disabled={busy || msg.trim().length < 5}>{busy ? "Sending…" : "Send report"}</button>
    </form>
  );
}
