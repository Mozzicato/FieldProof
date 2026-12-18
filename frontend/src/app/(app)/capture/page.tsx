"use client";

import { useCallback, useEffect, useState } from "react";
import EvidenceForm from "@/components/EvidenceForm";
import { Empty, Section } from "@/components/ui";
import { api, dt } from "@/lib/api";
import { flushOutbox, listOutbox, OutboxItem, removeOutbox } from "@/lib/outbox";

/** Field capture for officers on site: works offline, queues submissions locally, syncs when connectivity returns. */
export default function Capture() {
  const [projects, setProjects] = useState<any[]>([]);
  const [pid, setPid] = useState("");
  const [project, setProject] = useState<any>(null);
  const [outbox, setOutbox] = useState<OutboxItem[]>([]);
  const [sync, setSync] = useState<string | null>(null);

  const refreshOutbox = useCallback(() => listOutbox().then(setOutbox), []);
  const flush = useCallback(async () => {
    if (!navigator.onLine) return;
    const r = await flushOutbox();
    if (r.sent || r.failed) setSync(`Synced ${r.sent}, ${r.failed} still pending`);
    refreshOutbox();
  }, [refreshOutbox]);

  useEffect(() => {
    const want = new URLSearchParams(window.location.search).get("project");
    api("/api/projects").then((ps) => {
      setProjects(ps);
      if (want && ps.some((x: any) => x.id === want)) setPid(want);
      localStorage.setItem("fieldproof.projects", JSON.stringify(ps.map((p: any) => ({ id: p.id, name: p.name, ref: p.ref }))));
    }).catch(() => setProjects(JSON.parse(localStorage.getItem("fieldproof.projects") || "[]")));
    refreshOutbox();
    flush();
    window.addEventListener("online", flush);
    return () => window.removeEventListener("online", flush);
  }, [flush, refreshOutbox]);

  useEffect(() => {
    if (!pid) return setProject(null);
    const cacheKey = `fieldproof.project.${pid}`;
    api(`/api/projects/${pid}`).then((p) => { setProject(p); localStorage.setItem(cacheKey, JSON.stringify(p)); })
      .catch(() => setProject(JSON.parse(localStorage.getItem(cacheKey) || "null")));
  }, [pid]);

  return (
    <div className="mx-auto grid max-w-[1150px] gap-6 px-4 py-6 md:px-8 md:py-8 lg:grid-cols-[1.4fr_1fr] lg:gap-8">
      <div>
        <div className="kicker">Journey C · independent field verification</div>
        <h1 className="font-serif text-[30px] font-semibold">Field capture</h1>
        <p className="mt-1 text-mute">Capture photographs, GPS and inspection notes on site. With no connection, submissions are saved on this device and synced later without duplicates.</p>
        <div className="card mt-5 p-5">
          <label className="label">Project</label>
          <select className="field mb-4" value={pid} onChange={(e) => setPid(e.target.value)}>
            <option value="">Choose an assigned project…</option>
            {projects.map((p) => <option key={p.id} value={p.id}>{p.ref} · {p.name}</option>)}
          </select>
          {project ? <EvidenceForm key={project.id} project={project} milestones={project.milestones} onDone={refreshOutbox} />
            : <Empty>Select a project to begin.</Empty>}
        </div>
      </div>
      <div>
        <Section title="Outbox" kicker="Stored on this device" action={<button className="btn-line" onClick={flush}>Sync now</button>}>
          {sync && <div className="mb-2 text-[12.5px] text-mute">{sync}</div>}
          <div className="space-y-2">
            {outbox.map((o) => (
              <div key={o.id} className="card p-3 text-[12.5px]">
                <div className="font-medium">{o.projectName}</div>
                <div className="text-mute">{o.meta.kind?.replaceAll("_", " ")} · {o.files.length} file(s) · saved {dt(o.createdAt)}</div>
                {o.lastError && <div className="mt-1 text-high">{o.lastError} (attempt {o.attempts})</div>}
                <button className="mt-1 text-[11.5px] text-mute underline" onClick={async () => { if (confirm("Discard this capture? It has not been submitted.")) { await removeOutbox(o.id); refreshOutbox(); } }}>Discard</button>
              </div>
            ))}
            {!outbox.length && <Empty>Nothing waiting to sync.</Empty>}
          </div>
        </Section>
      </div>
    </div>
  );
}
