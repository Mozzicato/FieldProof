"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, getSession, Session, setSession } from "@/lib/api";

/** Guided judge tour: a floating step list that walks through the key moments of the demonstration. */

const KEY = "fieldproof.tour";
type State = { step: number; pid?: string; open: boolean };

const AMAKA = "amaka@northbridge.demo";
type Step = { title: string; body: string; as: string; path: (pid: string) => string; target?: string };

const STEPS: Step[] = [
  { title: "The portfolio at a glance", as: AMAKA, path: () => "/dashboard", target: "portfolio",
    body: "You are Amaka, the funder's portfolio manager. Each project carries one call (hold, check or ready), and the riskiest come first. \"Paid ahead of verified work\" is money already out for work no independent person has confirmed." },
  { title: "Claim against reality", as: AMAKA, path: (p) => `/projects/${p}?tab=overview`, target: "position",
    body: "The verdict comes first: hold further payment. The contractor says 80% is done, the inspector saw 35%, and only 20% is verified, yet 74% has been paid. On the right are the next steps; click one to jump to it." },
  { title: "The payment release gate", as: AMAKA, path: (p) => `/projects/${p}?tab=overview`, target: "gate",
    body: "For each milestone, the gate recommends release, partial release or hold, based only on verified work. Click a held row to see its blockers. In Finance, recording a payment above the evidence-backed amount requires an audited override." },
  { title: "Trend and forecast", as: AMAKA, path: (p) => `/projects/${p}?tab=overview`, target: "timeline",
    body: "Reported progress kept climbing while observed progress stalled, and payments followed the claims. At the observed rate, the forecast shows how late completion really is." },
  { title: "Caught automatically", as: AMAKA, path: (p) => `/projects/${p}?tab=discrepancies`, target: "discrepancies",
    body: "The rules found a roof photo reused from another school's project, and a 'site' photo taken 3.9 km from the approved location. Open one to see the evidence and why it was flagged. Each one is a signal for review, not an accusation." },
  { title: "Ask the evidence", as: AMAKA, path: (p) => `/projects/${p}?tab=assistant`, target: "assistant",
    body: "Ask: \"Should we release the next payment?\" Every statement in the answer is typed (verified fact, reported claim, missing information) and cites the project records it rests on. Statements without a citation are downgraded." },
  { title: "In the field: voice notes", as: "grace@sentinel.demo", path: (p) => `/capture?project=${p}`, target: "voice",
    body: "You are now Grace, an independent field monitor. Click \"Use sample (Pidgin)\", then \"Transcribe & draft\", or record your own note in Hausa, Yoruba, Pidgin or English. Whisper transcribes it and the AI turns it into a structured inspection draft for you to confirm. It works offline and syncs later." },
  { title: "Separation of duties", as: "daniel@clearview.demo", path: () => "/queue",
    body: "You are now Daniel, an independent verifier. Only decisions made here count as verified. The contractor cannot verify its own work, and the server enforces that." },
  { title: "A report anyone can check", as: AMAKA, path: (p) => `/projects/${p}?tab=overview`, target: "report",
    body: "Download the assurance report. It carries a QR code and fingerprint. Anyone, such as an auditor, journalist or community member, can open /verify, drop in the PDF, and confirm it is genuine and unaltered." },
];

export function startTour() {
  localStorage.setItem(KEY, JSON.stringify({ step: 0, open: true }));
}
const load = (): State | null => { try { return JSON.parse(localStorage.getItem(KEY) || "null"); } catch { return null; } };
const save = (s: State | null) => (s ? localStorage.setItem(KEY, JSON.stringify(s)) : localStorage.removeItem(KEY));

async function demoProject(): Promise<string> {
  const ps = await api<any[]>("/api/projects");
  return [...ps].sort((a, b) => (b.gate?.paid_ahead_of_verified || 0) - (a.gate?.paid_ahead_of_verified || 0))[0]?.id;
}

export default function Tour() {
  const [st, setSt] = useState<State | null>(null);
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const path = usePathname();

  useEffect(() => { setSt(load()); }, []);

  // highlight the step's target once it is on screen
  useEffect(() => {
    if (!st?.open) return;
    const target = STEPS[st.step]?.target;
    if (!target) return;
    let tries = 0, el: Element | null = null;
    const t = setInterval(() => {
      el = document.querySelector(`[data-tour="${target}"]`);
      if (el || ++tries > 30) {
        clearInterval(t);
        if (el) {
          el.scrollIntoView({ behavior: "smooth", block: "center" });
          el.classList.add("tour-glow");
        }
      }
    }, 150);
    return () => { clearInterval(t); document.querySelectorAll(".tour-glow").forEach((n) => n.classList.remove("tour-glow")); };
  }, [st, path]);

  if (!st) return null;

  async function go(i: number) {
    if (i >= STEPS.length) { save(null); setSt(null); return; }
    setBusy(true);
    try {
      const step = STEPS[i];
      const s = getSession();
      const pid = st!.pid || await demoProject();
      const next = { step: i, pid, open: true };
      save(next);
      if (!s || s.user.email !== step.as) {
        const ns = await api<Session>("/api/auth/login", { body: { email: step.as, password: "fieldproof-demo" } });
        setSession(ns);
        window.location.href = step.path(pid); // full reload so the whole app picks up the new identity
        return;
      }
      setSt(next);
      router.push(step.path(pid));
    } finally { setBusy(false); }
  }

  if (!st.open) {
    return (
      <button onClick={() => { const n = { ...st, open: true }; save(n); setSt(n); }}
        className="fixed bottom-5 right-5 z-50 rounded-full bg-claim px-4 py-2 text-[13px] font-semibold text-white shadow-lg">
        Guided tour · {st.step + 1}/{STEPS.length}
      </button>
    );
  }

  const step = STEPS[st.step];
  const s = getSession();
  const needsSwitch = s && s.user.email !== step.as;
  return (
    <div className="fixed bottom-3 right-3 z-50 w-[calc(100vw-1.5rem)] max-w-[360px] md:bottom-5 md:right-5 overflow-hidden rounded-[4px] border border-ink/20 bg-sheet shadow-2xl">
      <div className="flex items-center justify-between bg-ink px-4 py-2 text-paper">
        <span className="text-[11px] font-semibold uppercase tracking-[.12em] text-claim">Guided tour · {st.step + 1} of {STEPS.length}</span>
        <div className="flex gap-3 text-[12px] text-paper/60">
          <button onClick={() => { const n = { ...st, open: false }; save(n); setSt(n); }} className="hover:text-paper">Minimise</button>
          <button onClick={() => { save(null); setSt(null); }} className="hover:text-paper">End</button>
        </div>
      </div>
      <div className="h-[3px] bg-rule-2"><div className="h-full bg-claim transition-all" style={{ width: `${(100 * (st.step + 1)) / STEPS.length}%` }} /></div>
      <div className="px-4 py-3">
        <div className="font-serif text-[18px] font-semibold leading-snug">{step.title}</div>
        <p className="mt-1.5 text-[13px] leading-relaxed text-ink-2">{step.body}</p>
        {needsSwitch && <p className="mt-2 text-[12px] text-claim">This step switches you to another role.</p>}
      </div>
      <div className="flex items-center justify-between border-t border-rule px-4 py-2.5">
        <button onClick={() => go(st.step - 1)} disabled={st.step === 0 || busy} className="text-[13px] text-mute hover:text-ink disabled:opacity-30">← Back</button>
        <div className="flex gap-2">
          <button onClick={() => go(st.step)} disabled={busy} className="btn-line !py-1 text-[12.5px]">Show me</button>
          <button onClick={() => go(st.step + 1)} disabled={busy} className="btn-ink !py-1 text-[12.5px]">
            {st.step === STEPS.length - 1 ? "Finish" : "Next →"}
          </button>
        </div>
      </div>
    </div>
  );
}
