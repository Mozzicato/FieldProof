"use client";

import Link from "next/link";
import ImpactSection from "@/components/Impact";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo } from "@/components/Shell";
import { startTour } from "@/components/Tour";
import { api, API, getSession, moneyShort, pct, Session, setSession } from "@/lib/api";

type Demo = {
  ref: string; name: string; location: string; currency: string; contract_value: number; disbursed: number; disbursed_pct: number;
  reported_pct: number; observed_pct: number; verified_pct: number; open_discrepancies: number;
  paid_ahead_of_verified: number; paid_ahead_of_observed: number; holds: number;
};

const ROLES = [
  { email: "amaka@northbridge.demo", who: "Amaka Obi", role: "Funder · Portfolio Manager", to: "/dashboard",
    try: "See where money ran ahead of evidence, and which payments the release gate is holding." },
  { email: "ibrahim@sahelbuild.demo", who: "Ibrahim Musa", role: "Contractor · Project Manager", to: "/capture",
    try: "Submit a progress claim. Notice you cannot verify your own work." },
  { email: "grace@sentinel.demo", who: "Grace Eze", role: "Independent Field Monitor", to: "/capture",
    try: "Record an inspection offline, or speak a voice note in Hausa, Yoruba, Pidgin or English." },
  { email: "daniel@clearview.demo", who: "Daniel Adeyemi", role: "Independent Verifier", to: "/queue",
    try: "Work the verification queue. Only your decisions count as verified." },
];

export default function Landing() {
  const router = useRouter();
  const [demo, setDemo] = useState<Demo | null>(null);
  const [signedIn, setSignedIn] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    setSignedIn(!!getSession());
    fetch(`${API}/api/public/demo`).then((r) => r.json())
      .then((d) => setDemo([...d.projects].sort((a: Demo, b: Demo) => b.paid_ahead_of_verified - a.paid_ahead_of_verified)[0] || null))
      .catch(() => {});
  }, []);

  async function enter(email: string, to: string, tour = false) {
    setBusy(email);
    try {
      const s = await api<Session>("/api/auth/login", { body: { email, password: "fieldproof-demo" } });
      setSession(s);
      if (tour) startTour();
      router.push(to);
    } catch {
      setBusy(null);
      router.push("/login");
    }
  }

  const d = demo;
  const cur = d?.currency || "NGN";

  return (
    <div className="min-h-screen">
      {/* ---------- hero ---------- */}
      <header className="relative overflow-hidden bg-ink text-paper">
        <nav className="relative z-10 mx-auto flex max-w-[1180px] items-center justify-between gap-3 px-4 py-4 md:px-8 md:py-5">
          <Logo />
          <div className="flex items-center gap-3 text-[13px] md:gap-5">
            <a href="#how" className="hidden text-paper/70 hover:text-paper sm:inline">How it works</a>
            <a href="#impact" className="hidden text-paper/70 hover:text-paper sm:inline">Impact</a>
            <a href="#roles" className="hidden text-paper/70 hover:text-paper md:inline">Try a role</a>
            {signedIn ? <Link href="/dashboard" className="rounded-[3px] border border-paper/30 px-3 py-1.5 hover:bg-paper/10">Open dashboard →</Link>
              : <Link href="/login" className="rounded-[3px] border border-paper/30 px-3 py-1.5 hover:bg-paper/10">Sign in</Link>}
          </div>
        </nav>

        <div className="relative z-10 mx-auto grid max-w-[1180px] gap-10 px-4 pb-14 pt-6 md:px-8 md:pb-20 md:pt-10 lg:grid-cols-[1.15fr_1fr] lg:gap-12">
          <div>
            <div className="kicker !text-claim">Delivery assurance for public and donor-funded projects</div>
            <h1 className="mt-4 font-serif text-[40px] font-semibold leading-[1.02] tracking-tight md:text-[54px]">
              {d ? <>{moneyShort(d.disbursed, cur)} paid.<br /><span className="text-sky-300">{pct(d.observed_pct)}</span> built.</> : <>Paid for it.<br />Was it built?</>}
            </h1>
            <p className="mt-6 max-w-[540px] text-[16px] leading-relaxed text-paper/75">
              Progress reports are written by the people who get paid for progress. FieldProof keeps <b className="text-paper">what was reported</b>,
              {" "}<b className="text-paper">what independent monitors observed</b> and <b className="text-paper">what a person verified</b> as three separate records.
              Payments are held until the evidence supports them.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <button onClick={() => enter(ROLES[0].email, "/dashboard", true)} disabled={!!busy}
                className="rounded-[3px] bg-claim px-5 py-2.5 text-[14px] font-semibold text-white shadow-sm transition hover:brightness-110">
                {busy === ROLES[0].email ? "Opening…" : "Take the 3-minute guided tour →"}
              </button>
              <a href="#roles" className="rounded-[3px] border border-paper/30 px-5 py-2.5 text-[14px] hover:bg-paper/10">Explore as any role</a>
            </div>
            <p className="mt-4 text-[12px] text-paper/45">No sign-up. One click signs you in to a fictional demonstration project; all data is simulated.</p>
            {d && <p className="mt-2 text-[12.5px] text-paper/60">Or see what the community sees: <Link href={`/p/${d.ref}`} className="text-claim underline">the public site page behind the QR sign →</Link></p>}
          </div>

          {/* live ledger card */}
          <div className="self-center rounded-[4px] border border-paper/15 bg-paper/[0.04] p-6 backdrop-blur-sm">
            <div className="flex items-center justify-between">
              <div className="kicker !text-paper/50">Live demo project · {d?.ref || "…"}</div>
              <span className="rounded-[2px] bg-claim/20 px-1.5 text-[10px] font-semibold uppercase tracking-wider text-claim">Simulated</span>
            </div>
            <div className="mt-1 font-serif text-[18px] font-semibold leading-snug">{d?.name || "Loading the demonstration project…"}</div>
            <div className="mt-5 space-y-3">
              {[["Reported by contractor", d?.reported_pct, "hatch", "text-claim"],
                ["Observed by field monitor", d?.observed_pct, "bg-sky-400", "text-sky-300"],
                ["Verified by a person", d?.verified_pct, "bg-emerald-400", "text-emerald-300"],
                ["Contract value paid", d?.disbursed_pct, "bg-paper/80", "text-paper"]].map(([l, v, fill, tone]) => (
                <div key={l as string}>
                  <div className="flex justify-between text-[12px]"><span className="text-paper/60">{l}</span><span className={`font-semibold tabular-nums ${tone}`}>{v == null ? "—" : pct(v as number)}</span></div>
                  <div className="mt-1 h-[8px] overflow-hidden rounded-[1px] bg-paper/10">
                    <div className={`h-full ${fill} transition-all duration-1000`} style={{ width: `${Math.min(100, (v as number) || 0)}%` }} />
                  </div>
                </div>
              ))}
            </div>
            <div className="mt-6 grid grid-cols-3 gap-px overflow-hidden rounded-[3px] border border-paper/15 bg-paper/15 text-[11px]">
              <Fig label="Paid ahead of verified" value={d ? moneyShort(d.paid_ahead_of_verified, cur) : "…"} tone="text-red-300" />
              <Fig label="Payments on hold" value={d ? String(d.holds) : "…"} tone="text-amber-300" />
              <Fig label="Open discrepancies" value={d ? String(d.open_discrepancies) : "…"} tone="text-paper" />
            </div>
          </div>
        </div>
        <svg className="pointer-events-none absolute -right-40 -top-20 opacity-[.06]" width="760" height="760" viewBox="0 0 100 100">
          {Array.from({ length: 14 }).map((_, i) => <circle key={i} cx="50" cy="50" r={3 + i * 3.6} fill="none" stroke="white" strokeWidth=".25" />)}
          <path d="M50 0V100M0 50H100" stroke="white" strokeWidth=".25" />
        </svg>
      </header>

      {/* ---------- problem, with sources ---------- */}
      <section className="border-b border-rule bg-sheet">
        <div className="mx-auto max-w-[1180px] px-4 py-12 md:px-8">
          <div className="kicker">The problem, in Nigeria&apos;s own numbers</div>
          <div className="mt-4 grid grid-cols-1 gap-6 md:grid-cols-4">
            {[["11,886", "federal projects found abandoned by the Presidential Projects Assessment Committee, needing an estimated ₦7.78trn to finish.", "PPAC 2011, cited in Senate debate"],
              ["~52%", "of 2024 federal capital projects tracked by BudgIT showed evidence of delivery. 92 projects worth ₦15.07bn were “delivered” only on paper.", "BudgIT Tracka 2024–26"],
              ["643", "of 3,265 tracked constituency projects had not started at all; 774 had no specified location.", "Tracka, Jan 2020 – Jun 2021"],
              ["~20%", "of Nigeria’s 30,000+ primary health centres are fully functional. In a 6-state audit only 29% of “revitalised” PHCs met the benchmark.", "SOFPON 2026; BudgIT PHC audit"]].map(([n, t, src]) => (
              <div key={n}>
                <div className="font-serif text-[34px] font-semibold leading-none text-claim">{n}</div>
                <p className="mt-2 text-[13.5px] leading-relaxed text-ink-2">{t}</p>
                <div className="mt-1 text-[11px] text-mute">{src}</div>
              </div>
            ))}
          </div>
          <p className="mt-6 max-w-[860px] text-[14px] leading-relaxed text-ink-2">
            The pattern is the same everywhere: <b>payment follows the progress certificate</b>, and the certificate is written by the people paid for progress.
            Tracking campaigns like ICPC&apos;s CEPTI find the gaps, but months after the money has gone. FieldProof moves that check to <b>before</b> each payment.
          </p>
        </div>
      </section>

      {/* ---------- how ---------- */}
      <section id="how" className="mx-auto max-w-[1180px] px-4 py-12 md:px-8 md:py-16">
        <div className="kicker">How it works</div>
        <h2 className="mt-2 font-serif text-[26px] font-semibold tracking-tight md:text-[32px]">From the site to the payment decision</h2>
        <div className="mt-8 grid grid-cols-1 gap-4 md:grid-cols-4">
          {[["01", "Capture", "Photos, GPS and voice notes from the site. Works offline and syncs later. Every file is hashed when it arrives."],
            ["02", "Detect", "Nine explainable rules plus AI photo and document checks: GPS mismatch, reused photos, progress gaps, stale inspections, payments ahead of evidence."],
            ["03", "Verify", "Independent reviewers decide what counts as verified. A contractor can never verify its own work."],
            ["04", "Gate & report", "The release gate recommends how much to pay against the verified work. Every report is tamper-evident and can be checked publicly by QR code."]].map(([n, h, t]) => (
            <div key={n} className="card p-5">
              <div className="font-mono text-[12px] text-claim">{n}</div>
              <div className="mt-2 font-serif text-[19px] font-semibold">{h}</div>
              <p className="mt-2 text-[13px] leading-relaxed text-ink-2">{t}</p>
            </div>
          ))}
        </div>

        <div className="mt-12 grid gap-x-10 gap-y-6 md:grid-cols-3">
          {[["Three records, never merged", "Reported, observed and verified progress stay separate on every screen, report and AI answer."],
            ["AI flags it, people decide", "AI findings are labelled as signals. Only human decisions count as verified, and every AI statement cites its source records."],
            ["Payment release gate", "Each milestone gets release, partial or hold. Paying above the evidence needs a written reason, and that reason is audited."],
            ["Voice notes in local languages", "Field officers speak Hausa, Yoruba, Pidgin or English. The AI writes up a structured inspection draft for a person to confirm."],
            ["Tamper-evident by design", "Files are content-hashed and the audit trail is hash-chained. Anyone can check a report with its QR code."],
            ["Built for the field", "Works offline on a phone, with queued submissions that are safe to retry. Satellite and street maps of the approved site."],
            ["The community as a sensor", "A QR sign at the site opens a public page: what was paid, what was built. Anyone can report what they see; independent monitors review it."],
            ["Contractor track records", "Every inspection builds a record of how much of each contractor's claimed work was confirmed, so it follows the firm to its next contract."],
            ["Inspections expire", "Sites change. Confidence in an inspection halves every 30 days; after 60 it no longer supports releasing unverified claims."]].map(([h, t]) => (
            <div key={h} className="border-l-2 border-claim pl-4">
              <div className="font-semibold">{h}</div>
              <p className="mt-1 text-[13px] leading-relaxed text-ink-2">{t}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ---------- impact ---------- */}
      <section id="impact" className="border-t border-rule">
        <div className="mx-auto max-w-[1180px] px-4 py-12 md:px-8 md:py-16">
          <div className="kicker">Impact model · simulated</div>
          <h2 className="mt-2 font-serif text-[26px] font-semibold tracking-tight md:text-[32px]">What changes if payment waits for evidence</h2>
          <p className="mt-2 max-w-[760px] text-ink-2">
            The same simulated portfolio, run twice: once paying on the contractor&apos;s certificate, once paying only for independently verified work.
            Contractors, stalls and abandonments are identical; only the payment rule differs. The costs are shown next to the gains.
          </p>
          <div className="mt-8"><ImpactSection /></div>
        </div>
      </section>

      {/* ---------- roles ---------- */}
      <section id="roles" className="border-t border-rule bg-sheet">
        <div className="mx-auto max-w-[1180px] px-4 py-12 md:px-8 md:py-16">
          <div className="kicker">Try it</div>
          <h2 className="mt-2 font-serif text-[26px] font-semibold tracking-tight md:text-[32px]">Step into any role, one click</h2>
          <p className="mt-2 max-w-[620px] text-ink-2">Each role sees only its own organisation&apos;s projects and can do only what its role allows. Separation of duties is enforced by the server.</p>
          <div className="mt-8 grid grid-cols-1 gap-4 md:grid-cols-4">
            {ROLES.map((r) => (
              <button key={r.email} onClick={() => enter(r.email, r.to)} disabled={!!busy}
                className="card group flex flex-col p-5 text-left transition hover:-translate-y-0.5 hover:border-ink-2 hover:shadow-md">
                <div className="kicker">{r.role}</div>
                <div className="mt-1 font-serif text-[19px] font-semibold">{r.who}</div>
                <p className="mt-2 flex-1 text-[13px] leading-relaxed text-ink-2">{r.try}</p>
                <span className="mt-4 text-[13px] font-semibold text-claim group-hover:underline">{busy === r.email ? "Signing in…" : "Enter as " + r.who.split(" ")[0] + " →"}</span>
              </button>
            ))}
          </div>
        </div>
      </section>

      <footer className="border-t border-rule">
        <div className="mx-auto flex max-w-[1180px] flex-wrap items-center justify-between gap-3 px-4 py-6 text-[12px] text-mute md:px-8">
          <Logo small />
          <span>The demonstration organisations, people, places and figures are fictional. Simulated data.</span>
          <Link href="/verify" className="underline">Verify a FieldProof report</Link>
        </div>
      </footer>
    </div>
  );
}

function Fig({ label, value, tone }: { label: string; value: string; tone: string }) {
  return (
    <div className="bg-ink px-3 py-2.5">
      <div className="uppercase tracking-wider text-paper/45 text-[9.5px]">{label}</div>
      <div className={`mt-0.5 font-serif text-[20px] font-semibold ${tone}`}>{value}</div>
    </div>
  );
}
