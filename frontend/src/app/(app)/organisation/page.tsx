"use client";

import { useEffect, useState } from "react";
import { useSession } from "@/components/Shell";
import { ErrorNote, Field, Section } from "@/components/ui";
import { api, dt, ROLE_LABEL } from "@/lib/api";

const RULE_LABEL: Record<string, string> = {
  location_threshold_m: "Location mismatch threshold (m)",
  location_high_m: "Location mismatch — high severity above (m)",
  progress_gap_pct: "Progress gap that triggers a flag (pts)",
  progress_gap_high_pct: "Progress gap — high severity at (pts)",
  payment_ahead_pct: "Payment ahead of evidence tolerance (pts)",
  duplicate_hamming: "Duplicate image hash distance (0–64)",
  utilisation_followup_days: "Utilisation check expected within (days)",
};

export default function Organisation() {
  const { session } = useSession();
  const admin = session.role === "org_admin";
  const manager = ["org_admin", "portfolio_manager"].includes(session.role);
  const [members, setMembers] = useState<any[]>([]);
  const [rules, setRules] = useState<any>(null);
  const [vals, setVals] = useState<Record<string, number>>({});
  const [activity, setActivity] = useState<any[]>([]);
  const [inv, setInv] = useState({ name: "", email: "", role: "field_officer", temp_password: "" });
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    api("/api/organisation/members").then(setMembers);
    api("/api/rules").then((r) => { setRules(r); setVals(r.values); });
    if (admin) api("/api/organisation/activity").then(setActivity);
  };
  useEffect(load, [admin]); // eslint-disable-line react-hooks/exhaustive-deps

  async function invite(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api("/api/organisation/members", { body: inv });
      setMsg(`${inv.email} added as ${ROLE_LABEL[inv.role]}. Share the temporary password securely.`);
      setInv({ name: "", email: "", role: "field_officer", temp_password: "" });
      load();
    } catch (x: any) { setError(x.message); }
  }
  async function saveRules() {
    setError(null);
    try { await api("/api/rules", { method: "PUT", body: vals }); setMsg("Rule thresholds saved. They apply on the next check of each project."); load(); } catch (x: any) { setError(x.message); }
  }

  return (
    <div className="mx-auto max-w-[1150px] px-4 py-6 md:px-8 md:py-8">
      <div className="kicker">{session.org.type}</div>
      <h1 className="font-serif text-[30px] font-semibold">{session.org.name}</h1>
      {msg && <div className="mt-3 rounded-[3px] border border-verified/40 bg-verified-soft px-3 py-2 text-[13px]">{msg}</div>}
      <div className="mt-2"><ErrorNote error={error} /></div>

      <div className="mt-6 grid grid-cols-1 gap-8 lg:grid-cols-[1.2fr_1fr]">
        <Section title="Members" kicker="Role-based access">
          <div className="card divide-y divide-rule">
            {members.map((m) => (
              <div key={m.user_id} className="flex items-center justify-between px-4 py-2.5 text-[13px]">
                <span><b className="font-medium">{m.name}</b><span className="block text-[12px] text-mute">{m.email}</span></span>
                <span className="text-mute">{ROLE_LABEL[m.role]}</span>
              </div>
            ))}
          </div>
          {admin && (
            <form onSubmit={invite} className="card mt-4 grid gap-3 p-4 sm:grid-cols-2">
              <div className="kicker col-span-2">Invite a user</div>
              <Field label="Name"><input className="field" value={inv.name} onChange={(e) => setInv({ ...inv, name: e.target.value })} required /></Field>
              <Field label="Email"><input className="field" type="email" value={inv.email} onChange={(e) => setInv({ ...inv, email: e.target.value })} required /></Field>
              <Field label="Role"><select className="field" value={inv.role} onChange={(e) => setInv({ ...inv, role: e.target.value })}>
                {Object.entries(ROLE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
              <Field label="Temporary password"><input className="field" type="text" minLength={8} value={inv.temp_password} onChange={(e) => setInv({ ...inv, temp_password: e.target.value })} required /></Field>
              <div className="col-span-2"><button className="btn-ink">Add member</button></div>
            </form>
          )}
        </Section>

        {rules && (
          <Section title="Discrepancy rules" kicker="Configurable thresholds (PRD §10)">
            <div className="card space-y-2.5 p-4">
              {Object.keys(rules.defaults).map((k) => (
                <div key={k} className="grid grid-cols-[1fr_110px] items-center gap-3 text-[13px]">
                  <span>{RULE_LABEL[k] || k}<span className="block text-[11px] text-mute">default {rules.defaults[k]}</span></span>
                  <input className="field" type="number" value={vals[k] ?? ""} disabled={!manager} onChange={(e) => setVals({ ...vals, [k]: +e.target.value })} />
                </div>
              ))}
              {manager && <button className="btn-ink mt-2" onClick={saveRules}>Save thresholds</button>}
            </div>
            <div className="mt-4 space-y-1.5 text-[12px] text-mute">
              {Object.entries(rules.rules).map(([k, v]) => <div key={k}><span className="id text-ink-2">{k}</span> — {v as string}</div>)}
            </div>
          </Section>
        )}
      </div>

      {admin && (
        <Section title="User activity" kicker="Latest 200 actions by members of this organisation">
          <div className="card overflow-x-auto"><div className="min-w-[640px] divide-y divide-rule">
            {activity.map((a) => (
              <div key={a.seq} className="grid grid-cols-[150px_1fr_1fr_120px] gap-3 px-4 py-1.5 text-[12.5px]">
                <span className="text-mute">{dt(a.ts)}</span><span>{a.actor}</span><span className="font-medium">{a.action}</span><span className="id text-mute">{a.entity_id}</span>
              </div>
            ))}
          </div></div>
        </Section>
      )}
    </div>
  );
}
