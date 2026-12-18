"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ContractorHint } from "@/components/ContractorRecord";
import SiteMap from "@/components/SiteMap";
import { ErrorNote, Field } from "@/components/ui";
import { api } from "@/lib/api";

const ROLES_ORG = [
  ["funder_org_id", "Funding organisation", "funder"],
  ["implementer_org_id", "Implementing organisation", "implementer"],
  ["contractor_org_id", "Contractor", "contractor"],
  ["monitor_org_id", "Independent monitoring organisation", "monitor"],
  ["assurance_org_id", "Assurance / verification organisation", "assurance"],
] as const;

export default function NewProject() {
  const router = useRouter();
  const [orgs, setOrgs] = useState<any[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [f, setF] = useState<any>({
    name: "", description: "", category: "", funding_ref: "", contract_ref: "", currency: "NGN",
    approved_budget: "", contract_value: "", location_name: "", lat: null, lng: null, site_radius_m: 300,
    planned_start: "", expected_completion: "", approved_scope: "", objectives: "", expected_beneficiaries: "",
    funder_org_id: "", implementer_org_id: "", contractor_org_id: "", monitor_org_id: "", assurance_org_id: "", is_simulated: false,
  });
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  useEffect(() => { api("/api/organisations").then(setOrgs); }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const body: any = { ...f };
    for (const k of ["approved_budget", "contract_value", "site_radius_m"]) body[k] = Number(body[k] || 0);
    for (const k of ["planned_start", "expected_completion", ...ROLES_ORG.map((r) => r[0])]) if (!body[k]) body[k] = null;
    if (body.lat == null) return setError("Set the approved project location on the map or enter coordinates.");
    try {
      const p = await api("/api/projects", { body });
      router.push(`/projects/${p.id}?tab=milestones`);
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <form onSubmit={submit} className="mx-auto max-w-[1100px] px-4 py-6 md:px-8 md:py-8">
      <div className="kicker">Journey A · step 1</div>
      <h1 className="font-serif text-[30px] font-semibold">Register a project</h1>
      <p className="mt-1 max-w-[640px] text-mute">A structured project record before implementation begins. The platform assigns a unique ID and reference; identity combines the funding reference, implementer, location, contract reference and scope so evidence cannot be attached to the wrong project.</p>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card space-y-3 p-5">
          <div className="kicker">Identity</div>
          <Field label="Project name"><input className="field" value={f.name} onChange={set("name")} required /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Category"><input className="field" value={f.category} onChange={set("category")} placeholder="Health infrastructure" /></Field>
            <Field label="Funding reference"><input className="field" value={f.funding_ref} onChange={set("funding_ref")} /></Field>
          </div>
          <Field label="Contract reference"><input className="field" value={f.contract_ref} onChange={set("contract_ref")} /></Field>
          <Field label="Description"><textarea className="field" rows={2} value={f.description} onChange={set("description")} /></Field>
          <div className="kicker pt-2">Parties</div>
          {ROLES_ORG.map(([k, label, type]) => (
            <Field key={k} label={label}>
              <select className="field" value={f[k]} onChange={set(k)}>
                <option value="">—</option>
                {orgs.filter((o) => o.type === type || (type === "assurance" && o.type === "monitor")).map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
              </select>
              {k === "contractor_org_id" && <ContractorHint orgId={f.contractor_org_id} />}
            </Field>
          ))}
        </div>

        <div className="space-y-6">
          <div className="card space-y-3 p-5">
            <div className="kicker">Location</div>
            <Field label="Location name"><input className="field" value={f.location_name} onChange={set("location_name")} required /></Field>
            <SiteMap center={f.lat != null ? { lat: f.lat, lng: f.lng } : null} radius={Number(f.site_radius_m)} height={230}
              onPick={(lat, lng) => setF((x: any) => ({ ...x, lat, lng }))} />
            <div className="grid grid-cols-3 gap-3">
              <Field label="Latitude"><input className="field" type="number" step="any" value={f.lat ?? ""} onChange={(e) => setF({ ...f, lat: e.target.value === "" ? null : +e.target.value })} /></Field>
              <Field label="Longitude"><input className="field" type="number" step="any" value={f.lng ?? ""} onChange={(e) => setF({ ...f, lng: e.target.value === "" ? null : +e.target.value })} /></Field>
              <Field label="Site radius (m)"><input className="field" type="number" value={f.site_radius_m} onChange={set("site_radius_m")} /></Field>
            </div>
            <p className="text-[11.5px] text-mute">Click the map to set the approved site.</p>
          </div>
          <div className="card space-y-3 p-5">
            <div className="kicker">Budget and schedule</div>
            <div className="grid grid-cols-[90px_1fr_1fr] gap-3">
              <Field label="Currency"><input className="field" value={f.currency} onChange={set("currency")} /></Field>
              <Field label="Approved budget"><input className="field" type="number" value={f.approved_budget} onChange={set("approved_budget")} required /></Field>
              <Field label="Contract value"><input className="field" type="number" value={f.contract_value} onChange={set("contract_value")} /></Field>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Planned start"><input className="field" type="date" value={f.planned_start} onChange={set("planned_start")} /></Field>
              <Field label="Expected completion"><input className="field" type="date" value={f.expected_completion} onChange={set("expected_completion")} /></Field>
            </div>
          </div>
        </div>
      </div>

      <div className="card mt-6 grid gap-4 p-5 md:grid-cols-3">
        <Field label="Approved scope"><textarea className="field" rows={4} value={f.approved_scope} onChange={set("approved_scope")} required /></Field>
        <Field label="Project objectives"><textarea className="field" rows={4} value={f.objectives} onChange={set("objectives")} /></Field>
        <Field label="Expected beneficiaries"><textarea className="field" rows={4} value={f.expected_beneficiaries} onChange={set("expected_beneficiaries")} /></Field>
      </div>

      <div className="mt-5 flex items-center gap-4">
        <button className="btn-ink px-5 py-2">Register project</button>
        <label className="flex items-center gap-2 text-[13px] text-mute">
          <input type="checkbox" checked={f.is_simulated} onChange={set("is_simulated")} /> Label as simulated data
        </label>
      </div>
      <div className="mt-3"><ErrorNote error={error} /></div>
    </form>
  );
}
