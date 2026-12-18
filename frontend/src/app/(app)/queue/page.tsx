"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import EvidenceDetail from "@/components/EvidenceDetail";
import { useSession } from "@/components/Shell";
import { Empty, Kind, Modal, Status } from "@/components/ui";
import { api, dt, pct } from "@/lib/api";

export default function Queue() {
  const { session } = useSession();
  const [rows, setRows] = useState<any[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [mine, setMine] = useState(true);
  const load = useCallback(() => api("/api/verification-queue").then(setRows), []);
  useEffect(() => { load(); }, [load]);
  const list = (rows || []).filter((r) => !mine || r.can_review);
  const reviewer = ["verifier", "portfolio_manager"].includes(session.role);

  return (
    <div className="mx-auto max-w-[1200px] px-4 py-6 md:px-8 md:py-8">
      <div className="kicker">FR-06 · human decisions only</div>
      <h1 className="font-serif text-[26px] font-semibold md:text-[30px]">Verification queue</h1>
      <p className="mt-1 max-w-[700px] text-mute">Evidence awaiting an independent decision. You cannot review submissions from your own organisation, and delivery organisations cannot verify their own projects.</p>
      {reviewer && (
        <label className="mt-4 flex items-center gap-2 text-[13px]"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} />Only items I am permitted to review</label>
      )}
      <div className="card mt-4 overflow-x-auto"><div className="min-w-[860px] divide-y divide-rule">
        {list.map((e) => (
          <button key={e.id} onClick={() => setOpen(e.id)} className="grid w-full grid-cols-[110px_160px_1.3fr_1fr_120px_130px] items-center gap-3 px-4 py-3 text-left text-[13px] hover:bg-paper">
            <span className="id">{e.id}</span>
            <Kind k={e.kind} />
            <span className="min-w-0"><span className="font-medium">{e.milestone || "Project-level"}</span><span className="block truncate text-[12px] text-mute">{e.project.ref} · {e.project.name}</span></span>
            <span className="text-[12px]">{e.claimed_pct != null ? <span className="text-claim">claims {pct(e.claimed_pct)}</span> : e.observed_pct != null ? <span className="text-observed">observed {pct(e.observed_pct)}</span> : null}
              <span className="block text-mute">{e.submitter} · {e.submitter_org}</span></span>
            <span className="text-[12px] text-mute">{dt(e.submitted_at)}</span>
            <span className="text-right"><Status s={e.status} /></span>
          </button>
        ))}
        {rows && !list.length && <div className="p-6"><Empty>Nothing waiting for you.</Empty></div>}
        </div>
      </div>
      {open && (
        <Modal title={`Review ${open}`} wide onClose={() => { setOpen(null); load(); }}>
          <EvidenceDetail id={open} onChanged={load} onRef={setOpen} />
          <div className="mt-4 text-[12.5px]">
            <Link className="underline" href={`/projects/${rows?.find((r) => r.id === open)?.project.id}?tab=evidence`}>Open project workspace →</Link>
          </div>
        </Modal>
      )}
    </div>
  );
}
