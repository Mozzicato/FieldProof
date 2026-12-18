"use client";

import { useEffect, useMemo, useState } from "react";
import { API, moneyShort } from "@/lib/api";

type Stat = { mean: number; min: number; max: number; n: number } | null;
type Impact = {
  config: Record<string, number>;
  metrics: { key: string; label: string; unit: string; base: Stat; fp: Stat; change_pct: Stat }[];
  tradeoffs: { key: string; label: string; unit: string; value: Stat }[];
  loss_avoided: Stat; return_per_naira_inspected: Stat;
  series: { month: number; ahead_base: number; ahead_fp: number }[];
  sensitivity: { inspect_every_months: number; exposure_avg_fp: number; abandon_detect_months_fp: number | null; honest_delay_months: number; inspection_cost: number; return_per_naira_inspected: number }[];
  by_share_bad: { share_bad: number; return_per_naira_inspected: number }[];
  note: string;
};

// validated palette (claim orange / verified green) on the light sheet surface
const BASE = "#c2620a", FP = "#2b8a5e";
const fmt = (v: number | undefined | null, unit: string) =>
  v == null ? "—" : unit === "naira" ? moneyShort(v) : `${v.toFixed(1)} mo`;

export default function ImpactSection() {
  const [r, setR] = useState<Impact | null>(null);
  useEffect(() => { fetch(`${API}/api/public/impact`).then((x) => x.json()).then(setR).catch(() => {}); }, []);
  if (!r) return <div className="py-10 text-center text-mute">Running the simulated portfolio…</div>;
  const c = r.config;
  return (
    <div>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1.1fr_1fr]">
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[520px] text-[13px]">
            <thead>
              <tr className="border-b border-rule text-left text-[11.5px] text-mute">
                <th className="px-4 py-2 font-normal">Same {c.projects} projects, {c.months} months, {r.metrics[0].base?.n} random worlds</th>
                <th className="px-3 py-2 font-normal">Pay on certificate</th><th className="px-3 py-2 font-normal">FieldProof gate</th>
                <th className="px-3 py-2 font-normal">Change</th>
              </tr>
            </thead>
            <tbody>
              {r.metrics.map((m) => (
                <tr key={m.key} className="border-b border-rule-2">
                  <td className="px-4 py-2.5">{m.label}</td>
                  <td className="px-3 tabular-nums">{fmt(m.base?.mean, m.unit)}</td>
                  <td className="px-3 font-semibold tabular-nums text-verified">{fmt(m.fp?.mean, m.unit)}</td>
                  <td className="px-3 tabular-nums">
                    {m.change_pct ? <><b>{Math.round(m.change_pct.mean)}%</b><span className="block text-[11px] text-mute">{Math.round(m.change_pct.min)}% to {Math.round(m.change_pct.max)}%</span></> : "—"}
                  </td>
                </tr>
              ))}
              {r.tradeoffs.map((t) => (
                <tr key={t.key} className="border-b border-rule-2 bg-claim-soft/40">
                  <td className="px-4 py-2.5"><span className="mr-1.5 rounded-[2px] bg-claim px-1 text-[9.5px] font-semibold uppercase tracking-wider text-white">Cost</span>{t.label}</td>
                  <td className="px-3 text-mute">—</td>
                  <td className="px-3 font-semibold tabular-nums">{t.unit === "naira" ? moneyShort(t.value?.mean) : `+${t.value?.mean.toFixed(1)} mo`}</td>
                  <td className="px-3" />
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ExposureChart series={r.series} />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="card p-5">
          <div className="kicker">Return on inspection</div>
          <div className="mt-1 font-serif text-[30px] font-semibold text-verified">{r.return_per_naira_inspected?.mean.toFixed(1)}×</div>
          <p className="mt-1 text-[13px] text-ink-2">Naira not paid for work never done on abandoned sites, per naira spent inspecting (range {r.return_per_naira_inspected?.min.toFixed(1)}× to {r.return_per_naira_inspected?.max.toFixed(1)}× across worlds).</p>
        </div>
        <div className="card p-5">
          <div className="kicker">The honest trade-off</div>
          <p className="mt-2 text-[13px] leading-relaxed text-ink-2">
            Honest contractors wait about <b>{r.tradeoffs[0].value?.mean.toFixed(1)} months</b> longer to be paid, and late payment is itself a known cause of abandonment.
            The gate therefore says <i>release now</i> as soon as work is verified. Inspecting monthly cuts the wait to {r.sensitivity[0]?.honest_delay_months.toFixed(1)} months at {moneyShort(r.sensitivity[0]?.inspection_cost)} a portfolio.
          </p>
        </div>
        <div className="card p-5">
          <div className="kicker">Where it does not pay</div>
          <p className="mt-2 text-[13px] leading-relaxed text-ink-2">
            With no over-reporting contractors, inspections return {r.by_share_bad[0]?.return_per_naira_inspected.toFixed(1)}× their cost. The gain grows with the share who over-report:
            {" "}{r.by_share_bad.slice(1).map((x) => `${Math.round(x.share_bad * 100)}% → ${x.return_per_naira_inspected.toFixed(1)}×`).join(", ")}.
          </p>
        </div>
      </div>
      <p className="mt-3 text-[11.5px] text-mute">
        {r.note} Assumptions: {Math.round(c.share_bad * 100)}% of contractors heavily over-report (30–50 points) and stall often, {Math.round(c.share_optimistic * 100)}% run 10–20 points ahead;
        inspections every {c.inspect_every} months with ±{c.inspection_noise_pts}-point error at ₦{(c.inspection_cost_naira / 1000).toFixed(0)}k each. Model: backend/app/simulate.py.
      </p>
    </div>
  );
}

function ExposureChart({ series }: { series: Impact["series"] }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 560, H = 260, L = 46, R = 96, T = 18, B = 30;
  const [max, step] = useMemo(() => {
    const top = Math.max(...series.map((s) => s.ahead_base), 1);
    const raw = top / 4, mag = 10 ** Math.floor(Math.log10(raw));
    const st = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((v) => v >= raw) || raw;
    return [Math.ceil(top / st) * st, st];
  }, [series]);
  const x = (i: number) => L + (i * (W - L - R)) / (series.length - 1);
  const y = (v: number) => T + (H - T - B) * (1 - v / max);
  const path = (k: "ahead_base" | "ahead_fp") => series.map((s, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(s[k]).toFixed(1)}`).join("");
  const ticks = Array.from({ length: Math.round(max / step) + 1 }, (_, i) => i * step);
  const last = series[series.length - 1];
  const h = hover != null ? series[hover] : null;
  return (
    <div className="card p-4">
      <div className="kicker">Money paid ahead of physical work, whole portfolio</div>
      <div className="mt-1 flex gap-4 text-[12px]">
        <span className="flex items-center gap-1.5"><span className="inline-block h-[2px] w-4" style={{ background: BASE }} />Pay on certificate</span>
        <span className="flex items-center gap-1.5"><span className="inline-block h-[2px] w-4" style={{ background: FP }} />FieldProof gate</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-1 w-full" role="img" aria-label="Line chart: paid ahead of work by month, certificate payment versus FieldProof"
        onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const b = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
          const px = ((e.clientX - b.left) / b.width) * W;
          setHover(Math.max(0, Math.min(series.length - 1, Math.round(((px - L) / (W - L - R)) * (series.length - 1)))));
        }}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke="#ebe5d8" />
            <text x={L - 6} y={y(t) + 3.5} textAnchor="end" fontSize="10" fill="#6f7a83">{t >= 1e9 ? `₦${(t / 1e9).toFixed(1)}bn` : `₦${Math.round(t / 1e6)}m`}</text>
          </g>
        ))}
        {series.map((s, i) => (i % 3 === 0 || i === series.length - 1) && (
          <text key={s.month} x={x(i)} y={H - 10} textAnchor="middle" fontSize="10" fill="#6f7a83">m{s.month}</text>
        ))}
        <path d={path("ahead_base")} fill="none" stroke={BASE} strokeWidth="2" />
        <path d={path("ahead_fp")} fill="none" stroke={FP} strokeWidth="2" />
        <text x={x(series.length - 1) + 6} y={y(last.ahead_base) + 4} fontSize="10.5" fill="#3c4a56">certificate</text>
        <text x={x(series.length - 1) + 6} y={y(last.ahead_fp) + 4} fontSize="10.5" fill="#3c4a56">FieldProof</text>
        {h && hover != null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} stroke="#3c4a56" strokeDasharray="3 3" />
            <circle cx={x(hover)} cy={y(h.ahead_base)} r="4" fill={BASE} stroke="#fffdf8" strokeWidth="2" />
            <circle cx={x(hover)} cy={y(h.ahead_fp)} r="4" fill={FP} stroke="#fffdf8" strokeWidth="2" />
          </g>
        )}
      </svg>
      <div className="h-5 text-[12px] text-ink-2">
        {h ? <>Month {h.month}: certificate <b>{moneyShort(h.ahead_base)}</b> · FieldProof <b>{moneyShort(h.ahead_fp)}</b> paid ahead</> : <span className="text-mute">Hover for monthly values · mean of all worlds · simulated</span>}
      </div>
    </div>
  );
}
