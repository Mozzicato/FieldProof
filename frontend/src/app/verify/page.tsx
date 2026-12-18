"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Logo } from "@/components/Shell";
import { API, dt, moneyShort, pct } from "@/lib/api";

/** Public page: anyone holding a FieldProof PDF can check it is genuine and unaltered. The file never leaves the device. */
export default function Verify() {
  const [rid, setRid] = useState<string | null>(null);
  const [issue, setIssue] = useState<any>(null);
  const [notFound, setNotFound] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [file, setFile] = useState<string | null>(null);
  const [hash, setHash] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const r = new URLSearchParams(window.location.search).get("r");
    setRid(r);
    if (r) fetch(`${API}/api/public/reports/${encodeURIComponent(r)}`).then(async (x) => (x.ok ? setIssue(await x.json()) : setNotFound(true))).catch(() => setNotFound(true));
  }, []);

  async function check(f: File) {
    setBusy(true);
    setResult(null);
    setFile(f.name);
    const digest = await crypto.subtle.digest("SHA-256", await f.arrayBuffer());
    const sha = Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
    setHash(sha);
    const r = await fetch(`${API}/api/public/reports/check`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sha256: sha, report_id: rid }),
    }).then((x) => x.json()).catch(() => null);
    setResult(r);
    setBusy(false);
  }

  const shown = result?.report || issue;
  const s = shown?.summary;

  return (
    <div className="min-h-screen">
      <header className="border-b border-rule bg-ink text-paper">
        <div className="mx-auto flex max-w-[860px] items-center justify-between px-6 py-4">
          <Link href="/"><Logo /></Link>
          <span className="text-[12px] text-paper/60">Public report verification</span>
        </div>
      </header>
      <main className="mx-auto max-w-[860px] px-6 py-10">
        <div className="kicker">Is this report genuine?</div>
        <h1 className="mt-1 font-serif text-[34px] font-semibold tracking-tight">Verify a FieldProof report or payment memo</h1>
        <p className="mt-2 max-w-[640px] text-ink-2">
          Drop the PDF below. Your browser computes its SHA-256 fingerprint on this device; the file itself is never uploaded.
          The fingerprint is matched against the register of issued reports. Changing even one character breaks the match.
        </p>

        {rid && (
          <div className="card mt-6 p-4 text-[13px]">
            {notFound ? <span className="text-critical">No report with ID <b className="id">{rid}</b> has been issued.</span>
              : issue ? <span>The QR code points to report <b className="id">{issue.id}</b>, issued {dt(issue.issued_at)} by {issue.issued_by}. Drop the PDF to confirm the copy you hold is that report.</span>
              : "Looking up the report…"}
          </div>
        )}

        <label onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); e.dataTransfer.files[0] && check(e.dataTransfer.files[0]); }}
          className={`mt-6 flex cursor-pointer flex-col items-center justify-center rounded-[4px] border-2 border-dashed px-6 py-12 text-center transition ${drag ? "border-claim bg-claim-soft/40" : "border-rule bg-sheet hover:border-ink-2"}`}>
          <input type="file" accept="application/pdf" className="hidden" onChange={(e) => e.target.files?.[0] && check(e.target.files[0])} />
          <div className="font-serif text-[20px] font-semibold">{busy ? "Checking…" : file ? file : "Drop the report PDF here"}</div>
          <div className="mt-1 text-[12.5px] text-mute">{hash ? <span className="font-mono">SHA-256 {hash.slice(0, 32)}…</span> : "or click to choose a file"}</div>
        </label>

        {result && (
          result.match ? (
            <div className="mt-6 overflow-hidden rounded-[4px] border border-verified/40">
              <div className="flex items-center gap-3 bg-verified px-5 py-4 text-white">
                <span className="grid h-9 w-9 place-items-center rounded-full bg-white/20 text-[20px]">✓</span>
                <div>
                  <div className="font-serif text-[22px] font-semibold leading-tight">Genuine and unaltered</div>
                  <div className="text-[13px] text-white/80">This file is exactly report {result.report.id} as issued by FieldProof.</div>
                </div>
              </div>
              <Details r={result.report} s={s} />
            </div>
          ) : (
            <div className="mt-6 overflow-hidden rounded-[4px] border border-critical/40">
              <div className="flex items-center gap-3 bg-critical px-5 py-4 text-white">
                <span className="grid h-9 w-9 place-items-center rounded-full bg-white/20 text-[20px]">✕</span>
                <div>
                  <div className="font-serif text-[22px] font-semibold leading-tight">No match</div>
                  <div className="text-[13px] text-white/80">This file does not match any issued FieldProof report. It may have been edited, re-saved or produced elsewhere.</div>
                </div>
              </div>
              {result.expected_report && <div className="px-5 py-3 text-[13px]">The QR code refers to report {result.expected_report.id}, whose fingerprint is <span className="font-mono">{result.expected_report.pdf_sha256.slice(0, 32)}…</span>. Ask the issuer for an original copy.</div>}
            </div>
          )
        )}

        <div className="mt-10 grid gap-6 text-[13px] text-ink-2 md:grid-cols-3">
          <div><b className="text-ink">Fingerprint.</b> SHA-256 of the exact PDF bytes, recorded in the register when the report was generated.</div>
          <div><b className="text-ink">Audit chain.</b> Each report records the head of FieldProof&apos;s hash-chained audit trail at the moment of issue. Rewriting history would break the chain.</div>
          <div><b className="text-ink">What it proves.</b> That the report is authentic and unchanged. It does not make the findings in it true; the report says what evidence supports each one.</div>
        </div>
      </main>
    </div>
  );
}

function Details({ r, s }: { r: any; s: any }) {
  return (
    <div className="grid gap-x-8 gap-y-2 bg-sheet px-5 py-4 text-[13px] md:grid-cols-2">
      <Row k="Document" v={s?.document === "payment_memo" ? <b>Payment decision memo{s.verdict ? ` · verdict at issue: ${s.verdict}` : ""}</b> : "Assurance report"} />
      <Row k="Project" v={<>{s?.ref} · {s?.name}{s?.is_simulated && <span className="ml-2 rounded-[2px] bg-claim-soft px-1.5 text-[10px] font-semibold uppercase text-claim">Simulated</span>}</>} />
      <Row k="Issued" v={`${dt(r.issued_at)} by ${r.issued_by}`} />
      <Row k="Progress at issue" v={s ? `reported ${pct(s.reported_pct)} · observed ${pct(s.observed_pct)} · verified ${pct(s.verified_pct)}` : "—"} />
      <Row k="Paid ahead of verified work" v={s ? moneyShort(s.paid_ahead_of_verified, s.currency) : "—"} />
      <Row k="Audit chain today" v={r.audit_chain_intact ? <span className="text-verified">Intact ({r.audit_events_at_issue} events at issue)</span> : <span className="text-critical">Broken. Investigate.</span>} />
      <Row k="Anchor in chain" v={r.audit_head_still_in_chain ? <span className="text-verified">Present</span> : <span className="text-critical">Missing</span>} />
      {r.later_reports > 0 && <div className="md:col-span-2 text-high">{r.later_reports} newer report(s) exist for this project. This one may be out of date.</div>}
    </div>
  );
}
function Row({ k, v }: { k: string; v: React.ReactNode }) {
  return <div className="flex justify-between gap-4 border-b border-rule-2 py-1"><span className="text-mute">{k}</span><span className="text-right">{v}</span></div>;
}
