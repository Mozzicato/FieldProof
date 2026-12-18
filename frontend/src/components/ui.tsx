"use client";

import { useEffect, useState } from "react";
import { blobUrl, human } from "@/lib/api";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

const SEV: Record<string, string> = {
  critical: "bg-critical text-white border-critical",
  high: "bg-high/10 text-high border-high/40",
  medium: "bg-medium/10 text-medium border-medium/40",
  low: "bg-low/10 text-low border-low/40",
};
export function Severity({ s }: { s: string }) {
  return <span className={cx("inline-block justify-self-start rounded-[2px] border px-1.5 py-px text-[10.5px] font-semibold uppercase tracking-wider", SEV[s])}>{s}</span>;
}

const STATUS: Record<string, string> = {
  submitted: "text-ink-2 border-rule bg-rule-2",
  under_review: "text-observed border-observed/40 bg-observed-soft",
  verified: "text-verified border-verified/40 bg-verified-soft",
  rejected: "text-critical border-critical/40 bg-critical/5",
  requires_additional_evidence: "text-medium border-medium/40 bg-medium/10",
  disputed: "text-high border-high/40 bg-high/10",
  open: "text-high border-high/40 bg-high/5",
  under_investigation: "text-observed border-observed/40 bg-observed-soft",
  further_inspection: "text-medium border-medium/40 bg-medium/10",
  resolved: "text-verified border-verified/40 bg-verified-soft",
  dismissed: "text-mute border-rule bg-rule-2",
};
export function Status({ s }: { s: string }) {
  return <span className={cx("inline-block whitespace-nowrap rounded-full border px-2 py-px text-[11px] font-medium", STATUS[s] || STATUS.submitted)}>{human(s)}</span>;
}

const KIND: Record<string, [string, string]> = {
  contractor_report: ["Contractor claim", "text-claim border-claim/40 bg-claim-soft"],
  field_inspection: ["Independent inspection", "text-observed border-observed/40 bg-observed-soft"],
  beneficiary_feedback: ["Beneficiary feedback", "text-verified border-verified/40 bg-verified-soft"],
  document: ["Document", "text-ink-2 border-rule bg-rule-2"],
};
export function Kind({ k }: { k: string }) {
  const [l, c] = KIND[k] || [human(k), KIND.document[1]];
  return <span className={cx("inline-block justify-self-start self-center whitespace-nowrap rounded-[2px] border px-1.5 py-px text-[11px] font-medium", c)}>{l}</span>;
}

export function Ref({ id, onClick }: { id: string; onClick?: (id: string) => void }) {
  return (
    <button type="button" onClick={() => onClick?.(id)}
      className={cx("id rounded-[2px] border border-rule bg-paper px-1 py-px text-ink-2", onClick && "hover:border-ink-2 hover:text-ink")}>
      {id}
    </button>
  );
}

export function Stat({ label, value, sub, tone }: { label: string; value: React.ReactNode; sub?: React.ReactNode; tone?: string }) {
  return (
    <div className="px-4 py-3">
      <div className="kicker">{label}</div>
      <div className={cx("mt-1 font-serif text-[28px] leading-none font-semibold tabular-nums", tone)}>{value}</div>
      {sub && <div className="mt-1.5 text-[12px] text-mute">{sub}</div>}
    </div>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <div className="rounded-[4px] border border-dashed border-rule px-4 py-8 text-center text-[13px] text-mute">{children}</div>;
}

export function ErrorNote({ error }: { error: string | null }) {
  if (!error) return null;
  return <div className="rounded-[3px] border border-critical/30 bg-critical/5 px-3 py-2 text-[13px] text-critical">{error}</div>;
}

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: React.ReactNode; wide?: boolean }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-ink/40 p-6 backdrop-blur-[2px]" onMouseDown={onClose}>
      <div className={cx("card mt-8 w-full shadow-2xl", wide ? "max-w-5xl" : "max-w-xl")} onMouseDown={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between border-b border-rule px-5 py-3">
          <h3 className="font-serif text-[17px] font-semibold">{title}</h3>
          <button onClick={onClose} className="text-mute hover:text-ink" aria-label="Close">✕</button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function AuthImage({ documentId, className, alt }: { documentId: string; className?: string; alt?: string }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let url: string | null = null;
    blobUrl(`/api/documents/${documentId}/file`).then((u) => { url = u; setSrc(u); }).catch(() => setSrc(null));
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [documentId]);
  if (!src) return <div className={cx("animate-pulse bg-rule-2", className)} />;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={alt || documentId} className={className} />;
}

export function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-[11.5px] text-mute">{hint}</span>}
    </label>
  );
}

export function Section({ title, kicker, hint, action, children, tour }: { title: string; kicker?: string; hint?: React.ReactNode; action?: React.ReactNode; children: React.ReactNode; tour?: string }) {
  return (
    <section className="mb-7" data-tour={tour}>
      <div className="mb-3 flex flex-wrap items-end justify-between gap-x-4 gap-y-2">
        <div>
          {kicker && <div className="kicker">{kicker}</div>}
          <h2 className="font-serif text-[20px] font-semibold">{title}</h2>
          {hint && <p className="mt-0.5 max-w-[720px] text-[13.5px] text-ink-2">{hint}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

/** Secondary detail, closed by default so the page leads with what matters. */
export function Collapse({ title, summary, children, open }: { title: string; summary?: React.ReactNode; children: React.ReactNode; open?: boolean }) {
  return (
    <details className="group mb-4 rounded-[4px] border border-rule bg-sheet" open={open}>
      <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3 hover:bg-paper [&::-webkit-details-marker]:hidden">
        <span className="text-mute transition group-open:rotate-90">▸</span>
        <span className="font-serif text-[16px] font-semibold">{title}</span>
        {summary && <span className="ml-auto text-[13px] text-ink-2">{summary}</span>}
      </summary>
      <div className="border-t border-rule">{children}</div>
    </details>
  );
}

/** A small "i" that explains a figure on hover or tap, instead of a paragraph under every number. */
export function Info({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="relative inline-block align-middle">
      <button type="button" aria-label="What does this mean?" onClick={(e) => { e.preventDefault(); e.stopPropagation(); setOpen(!open); }}
        onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}
        className="ml-1 inline-flex h-4 w-4 items-center justify-center rounded-full border border-rule text-[10px] font-semibold normal-case tracking-normal text-mute hover:border-ink-2 hover:text-ink">i</button>
      {open && <span className="absolute left-1/2 top-5 z-30 w-64 -translate-x-1/2 rounded-[3px] bg-ink px-2.5 py-2 text-[12px] font-normal normal-case leading-snug tracking-normal text-paper shadow-lg">{text}</span>}
    </span>
  );
}
