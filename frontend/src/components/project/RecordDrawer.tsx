"use client";

import { d, download, human, money, pct } from "@/lib/api";
import EvidenceDetail from "../EvidenceDetail";
import { Modal, Ref, Status } from "../ui";
import { useProject } from "./ctx";
import DiscrepancyDetail from "./DiscrepancyDetail";

/** Opens any cited record by its ID, so every finding can be traced to its source. */
export default function RecordDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const { p, fin, disc, docs, evidence, reload, openRef } = useProject();
  const prefix = id.split("-")[0];
  const cur = p.currency;
  let title = id, body: React.ReactNode = <div className="text-mute">Record not found in this project.</div>;

  if (prefix === "EV") {
    title = `Evidence ${id}`;
    body = <EvidenceDetail id={id} onChanged={reload} onRef={openRef} />;
  } else if (prefix === "DSC") {
    title = `Discrepancy ${id}`;
    const x = disc.find((z) => z.id === id);
    if (x) body = <DiscrepancyDetail d={x} />;
  } else if (prefix === "FIN") {
    const f = fin.find((z) => z.id === id);
    title = `Financial record ${id}`;
    if (f) body = (
      <Table rows={[["Type", human(f.record_type)], ["Amount", money(f.amount, cur)], ["Date", d(f.record_date)], ["Reference", f.reference],
        ["Description", f.description], ["Milestone", f.milestone_id ? <Ref id={f.milestone_id} onClick={openRef} /> : <span className="text-high">Not linked to a milestone</span>],
        ["Source document", f.source_document_id ? <Ref id={f.source_document_id} onClick={openRef} /> : "—"], ["Import method", f.import_method]]} />
    );
  } else if (prefix === "MS") {
    const m = p.state.milestones.find((z: any) => z.id === id);
    const md = p.milestones.find((z: any) => z.id === id);
    title = `Milestone ${id}`;
    if (m) body = (
      <Table rows={[["Name", `${m.seq}. ${m.name}`], ["Completion criteria", md?.completion_criteria], ["Weight", pct(m.weight_pct)],
        ["Reported", pct(m.reported_pct)], ["Observed", <>{pct(m.observed_pct)} {m.observed_ref && <Ref id={m.observed_ref} onClick={openRef} />}</>],
        ["Verified", <>{pct(m.verified_pct)} {m.verified_ref && <span className="id">{m.verified_ref}</span>}</>],
        ["Scheduled payment", money(m.payment_amount, cur)], ["Paid", <>{money(m.paid_amount, cur)} {m.payment_refs.map((r: string) => <Ref key={r} id={r} onClick={openRef} />)}</>],
        ["Required evidence", <div key="r">{m.required_evidence.map((r: string) => (
          <div key={r}>{m.evidence_by_item[r]?.length ? "✓" : <span className="text-high">✗</span>} {r} {m.evidence_by_item[r]?.map((e: string) => <Ref key={e} id={e} onClick={openRef} />)}</div>))}</div>]]} />
    );
  } else if (prefix === "DOC") {
    const x = docs.find((z) => z.id === id);
    title = `Document ${id}`;
    if (x) body = (
      <>
        <Table rows={[["File", x.filename], ["Kind", human(x.kind)], ["Uploaded", d(x.uploaded_at)], ["Size", `${(x.size / 1024).toFixed(1)} KB`], ["SHA-256", <span key="s" className="id break-all">{x.sha256}</span>]]} />
        <button className="btn-line mt-4" onClick={() => download(`/api/documents/${x.id}/file`, x.filename)}>Download original</button>
      </>
    );
  } else if (prefix === "PRJ") {
    title = `Project ${p.ref}`;
    body = <Table rows={Object.entries(p.identity).map(([k, v]) => [human(k), String(v ?? "—")])} />;
  } else if (prefix === "VD") {
    const e = evidence.find((z) => z.decisions?.some((x: any) => x.id === id));
    const v = e?.decisions.find((x: any) => x.id === id);
    title = `Verification decision ${id}`;
    if (v) body = <Table rows={[["Evidence", <Ref key="e" id={e.id} onClick={openRef} />], ["Reviewer", v.reviewer], ["Decision", <Status key="s" s={v.decision} />],
      ["Verified %", pct(v.verified_pct)], ["Notes", v.notes], ["Date", d(v.created_at)]]} />;
  }

  return <Modal title={title} onClose={onClose} wide={prefix === "EV"}>{body}</Modal>;
}

function Table({ rows }: { rows: [string, React.ReactNode][] }) {
  return (
    <div className="divide-y divide-rule rounded-[3px] border border-rule text-[13px]">
      {rows.map(([k, v]) => (
        <div key={k} className="grid grid-cols-[110px_1fr] gap-3 px-3 py-1.5 sm:grid-cols-[160px_1fr]"><span className="text-mute">{k}</span><span className="min-w-0 break-words">{v ?? "—"}</span></div>
      ))}
    </div>
  );
}
