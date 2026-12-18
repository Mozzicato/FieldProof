"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { api, d as fmtDate, human } from "@/lib/api";
import { cx, Section } from "../ui";
import { useProject } from "./ctx";

/* Chart palette: validated (light surface #fffdf8, all six checks pass). Paid is grey context, planned is a dashed rule. */
const SERIES = [
  { key: "reported", label: "Contractor says", color: "#c2620a" },
  { key: "observed", label: "Inspector saw", color: "#2a78c2" },
  { key: "verified", label: "Verified", color: "#2f8a5a" },
] as const;
const PAID = "#6f7a83";

const W = 760, H = 250, L = 38, R = 136, T = 14, B = 26;

export default function Timeline() {
  const { p } = useProject();
  const [tl, setTl] = useState<any>(null);
  const [hover, setHover] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const svg = useRef<SVGSVGElement>(null);

  useEffect(() => { api(`/api/projects/${p.id}/timeline`).then(setTl).catch(() => {}); }, [p.id, p.state]);

  const geo = useMemo(() => {
    if (!tl?.points?.length) return null;
    const t = (s: string) => new Date(s + "T00:00:00").getTime();
    const dates = [...tl.points.map((x: any) => t(x.date)), ...tl.planned.map((x: any) => t(x.date))];
    const x0 = Math.min(...dates), x1 = Math.max(...dates, Date.now());
    const X = (s: string) => L + ((t(s) - x0) / (x1 - x0 || 1)) * (W - L - R);
    const Y = (v: number) => T + (1 - v / 100) * (H - T - B);
    const step = (k: string) => {
      let d = "";
      tl.points.forEach((pt: any, i: number) => {
        const x = X(pt.date), y = Y(pt[k]);
        d += i === 0 ? `M${x},${y}` : `H${x}V${y}`;
      });
      return d + `H${W - R}`;
    };
    const paidArea = step("paid") + `V${Y(0)}H${L}Z`;
    const planned = tl.planned.map((pt: any, i: number) => `${i ? "L" : "M"}${X(pt.date)},${Y(pt.pct)}`).join("");
    const months: { x: number; label: string }[] = [];
    const m = new Date(x0); m.setDate(1); m.setMonth(m.getMonth() + 1);
    while (m.getTime() <= x1) {
      months.push({ x: X(m.toISOString().slice(0, 10)), label: m.toLocaleDateString("en-GB", { month: "short" }) + (m.getMonth() === 0 ? ` ${m.getFullYear()}` : "") });
      m.setMonth(m.getMonth() + 1);
    }
    const last = tl.points[tl.points.length - 1];
    // direct end labels, nudged apart so they never collide
    const ends = [...SERIES.map((s) => ({ label: s.label, color: s.color, v: last[s.key] })), { label: "Paid", color: PAID, v: last.paid }]
      .sort((a, b) => b.v - a.v).map((e) => ({ ...e, y: Y(e.v) }));
    for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;
    return { X, Y, step, paidArea, planned, months, ends, today: X(new Date().toISOString().slice(0, 10)), exp: tl.expected_completion ? X(tl.expected_completion) : null };
  }, [tl]);

  if (!tl || !geo) return null;
  const f = tl.forecast;
  const pts = tl.points;
  const hp = hover != null ? pts[hover] : null;

  function move(e: React.MouseEvent) {
    const r = svg.current!.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * W;
    let best = 0, bd = Infinity;
    pts.forEach((pt: any, i: number) => { const dd = Math.abs(geo!.X(pt.date) - x); if (dd < bd) { bd = dd; best = i; } });
    setHover(best);
  }

  return (
    <Section tour="timeline" title="Progress and payment over time" hint="When work was claimed, inspected, verified and paid. The completion date is forecast from what inspectors saw, never from claims."
      action={<button className="text-[12.5px] underline" onClick={() => setTable(!table)}>{table ? "Chart" : "Table view"}</button>}>
      <div className="card grid grid-cols-1 lg:grid-cols-[1fr_250px]">
        <div className="relative border-r border-rule p-3">
          {/* legend */}
          <div className="mb-1 flex flex-wrap gap-4 px-1 text-[11.5px] text-ink-2">
            {SERIES.map((s) => <span key={s.key} className="flex items-center gap-1.5"><span className="inline-block h-[2px] w-4" style={{ background: s.color }} />{s.label}</span>)}
            <span className="flex items-center gap-1.5"><span className="inline-block h-2.5 w-4 opacity-25" style={{ background: PAID }} />Paid (% of contract)</span>
            <span className="flex items-center gap-1.5"><span className="inline-block w-4 border-t-2 border-dashed border-mute" />Planned</span>
          </div>
          {table ? (
            <div className="max-h-[250px] overflow-auto text-[12px]">
              <table className="w-full">
                <thead className="sticky top-0 bg-sheet text-left text-mute"><tr><th className="py-1">Date</th><th>Contractor says</th><th>Inspector saw</th><th>Verified</th><th>Paid</th><th>Records</th></tr></thead>
                <tbody className="tabular-nums">{pts.map((x: any) => (
                  <tr key={x.date} className="border-t border-rule-2"><td className="py-1">{fmtDate(x.date)}</td><td>{x.reported}%</td><td>{x.observed}%</td><td>{x.verified}%</td><td>{x.paid}%</td>
                    <td className="font-mono text-[11px] text-mute">{x.events.map((e: any) => e.ref).join(" ")}</td></tr>
                ))}</tbody>
              </table>
            </div>
          ) : (
            <svg ref={svg} viewBox={`0 0 ${W} ${H}`} className="w-full" onMouseMove={move} onMouseLeave={() => setHover(null)} role="img"
              aria-label="Reported, observed and verified progress and payments over time">
              {[0, 25, 50, 75, 100].map((v) => (
                <g key={v}>
                  <line x1={L} x2={W - R} y1={geo.Y(v)} y2={geo.Y(v)} stroke="#ebe5d8" />
                  <text x={L - 6} y={geo.Y(v) + 3.5} textAnchor="end" fontSize="10" fill="#6f7a83">{v}%</text>
                </g>
              ))}
              {geo.months.map((m) => <text key={m.x} x={m.x} y={H - 8} textAnchor="middle" fontSize="10" fill="#6f7a83">{m.label}</text>)}
              <path d={geo.paidArea} fill={PAID} opacity={0.16} />
              <path d={geo.step("paid")} fill="none" stroke={PAID} strokeWidth={1.25} opacity={0.7} />
              <path d={geo.planned} fill="none" stroke="#6f7a83" strokeWidth={1.5} strokeDasharray="4 4" />
              {geo.exp != null && <g><line x1={geo.exp} x2={geo.exp} y1={T} y2={H - B} stroke="#14202b" strokeDasharray="2 3" opacity={0.5} />
                <text x={geo.exp - 4} y={T + 9} textAnchor="end" fontSize="9.5" fill="#3c4a56">due</text></g>}
              <line x1={geo.today} x2={geo.today} y1={T} y2={H - B} stroke="#c2620a" opacity={0.35} />
              {SERIES.map((s) => <path key={s.key} d={geo.step(s.key)} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" />)}
              {geo.ends.map((e) => (
                <text key={e.label} x={W - R + 6} y={e.y + 3.5} fontSize="10.5" fill="#14202b">
                  <tspan fill={e.color}>■</tspan> {e.label} {Math.round(e.v)}%
                </text>
              ))}
              {hp && (
                <g pointerEvents="none">
                  <line x1={geo.X(hp.date)} x2={geo.X(hp.date)} y1={T} y2={H - B} stroke="#14202b" opacity={0.35} />
                  {SERIES.map((s) => <circle key={s.key} cx={geo.X(hp.date)} cy={geo.Y(hp[s.key])} r={4} fill={s.color} stroke="#fffdf8" strokeWidth={2} />)}
                </g>
              )}
              <rect x={L} y={T} width={W - L - R} height={H - T - B} fill="transparent" />
            </svg>
          )}
          {hp && !table && (
            <div className="pointer-events-none absolute top-10 rounded-[3px] border border-rule bg-sheet px-3 py-2 text-[11.5px] shadow-md"
              style={{ left: `calc(${(100 * geo.X(hp.date)) / W}% + ${geo.X(hp.date) > W * 0.6 ? "-190px" : "14px"})` }}>
              <div className="font-semibold">{fmtDate(hp.date)}</div>
              {SERIES.map((s) => <div key={s.key} className="flex justify-between gap-4"><span><span style={{ color: s.color }}>■</span> {s.label}</span><b className="tabular-nums">{hp[s.key]}%</b></div>)}
              <div className="flex justify-between gap-4"><span><span style={{ color: PAID }}>■</span> Paid</span><b className="tabular-nums">{hp.paid}%</b></div>
              {hp.events.length > 0 && <div className="mt-1 border-t border-rule-2 pt-1 text-mute">{[...new Set(hp.events.map((e: any) => human(e.kind)))].join(", ")} recorded</div>}
            </div>
          )}
        </div>
        <div className="p-4">
          <div className="kicker">Completion forecast</div>
          {f ? (
            <>
              <div className={cx("mt-1 font-serif text-[26px] font-semibold leading-tight", f.days_late > 0 ? "text-critical" : "text-verified")}>
                {new Date(f.projected_completion).toLocaleDateString("en-GB", { month: "short", year: "numeric" })}
              </div>
              <div className="text-[12.5px]">
                {f.days_late > 0 ? <><b className="text-critical">{f.days_late} days late</b> against {fmtDate(f.expected_completion)}</> : "On or ahead of schedule"}
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-[12px]">
                <div><div className="text-mute">Observed rate</div><b>{f.observed_rate_per_month}% / month</b></div>
                <div><div className="text-mute">Claimed vs observed</div><b>{f.reported_pct}% vs {f.observed_pct}%</b></div>
              </div>
              <p className="mt-3 text-[11px] leading-snug text-mute">{f.basis}</p>
            </>
          ) : <p className="mt-2 text-[12.5px] text-mute">No independent field inspection yet, so no forecast. Contractor claims are never used to forecast.</p>}
          <FirstLook pts={pts} />
        </div>
      </div>
      <p className="mt-1.5 text-[11.5px] text-mute">{tl.note}</p>
    </Section>
  );
}

/** The single most useful sentence on this chart: how much was paid before anyone independent looked. */
function FirstLook({ pts }: { pts: any[] }) {
  const firstObs = pts.find((x) => x.observed > 0);
  if (!firstObs) return null;
  const before = pts.filter((x) => x.date < firstObs.date).reduce((m, x) => Math.max(m, x.paid), 0);
  if (before <= 0) return null;
  return (
    <div className="mt-3 rounded-[3px] border-l-2 border-high bg-high/5 px-2.5 py-2 text-[12px]">
      <b>{before}%</b> of the contract was paid before the first independent inspection on {fmtDate(firstObs.date)}.
    </div>
  );
}
