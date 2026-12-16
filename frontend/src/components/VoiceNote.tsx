"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { cx } from "./ui";

const LANGS: [string, string][] = [["", "Detect automatically"], ["ha", "Hausa"], ["yo", "Yoruba"], ["ig", "Igbo"], ["pcm", "Nigerian Pidgin"], ["en", "English"]];

export type VoiceDraft = {
  detected_language: string; english_note: string; milestone_id: string; observed_pct: number | null;
  satisfies: string[]; issues: string[]; uncertain: string[];
};

/** Speak the inspection note; Whisper transcribes it and the AI drafts the structured record for the person to confirm. */
export default function VoiceNote({ projectId, onDraft }: { projectId: string; onDraft: (d: VoiceDraft, transcript: string, audio: File) => void }) {
  const [lang, setLang] = useState("");
  const [rec, setRec] = useState<MediaRecorder | null>(null);
  const [secs, setSecs] = useState(0);
  const [audio, setAudio] = useState<File | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const chunks = useRef<Blob[]>([]);

  useEffect(() => {
    if (!rec) return;
    const t = setInterval(() => setSecs((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [rec]);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

  function take(f: File) {
    setAudio(f);
    setRes(null);
    setUrl(URL.createObjectURL(f));
  }

  async function start() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunks.current = [];
      mr.ondataavailable = (e) => { if (e.data.size) chunks.current.push(e.data); };
      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const type = mr.mimeType || "audio/webm";
        take(new File(chunks.current, `voice-note-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}.${type.includes("mp4") ? "m4a" : "webm"}`, { type }));
      };
      mr.start();
      setSecs(0);
      setRec(mr);
    } catch {
      setError("Microphone not available. You can use the sample recording or upload an audio file.");
    }
  }
  function stop() { rec?.stop(); setRec(null); }

  async function sample() {
    const b = await (await fetch("/samples/voice-note-pidgin.wav")).blob();
    setLang("pcm");
    take(new File([b], "sample-voice-note-pidgin.wav", { type: "audio/wav" }));
  }

  async function transcribe() {
    if (!audio) return;
    if (!navigator.onLine) { setError("Offline: the recording will be attached to the submission. Transcribe it when back online."); return; }
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.append("audio", audio);
    form.append("language", lang);
    try {
      const r = await api(`/api/projects/${projectId}/voice-note`, { form });
      setRes(r);
      onDraft(r.draft, r.transcript, audio);
    } catch (x: any) { setError(x.message); } finally { setBusy(false); }
  }

  return (
    <div data-tour="voice" className="rounded-[3px] border border-observed/30 bg-observed-soft/40 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="label !mb-0 mr-1">Voice note</span>
        <select className="field !w-44 !py-1" value={lang} onChange={(e) => setLang(e.target.value)}>
          {LANGS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
        {!rec ? (
          <button type="button" onClick={start} className="btn-line !py-1"><span className="mr-1 text-critical">●</span>Record</button>
        ) : (
          <button type="button" onClick={stop} className="btn-ink !py-1"><span className="mr-1.5 inline-block h-2 w-2 animate-pulse rounded-full bg-red-400" />Stop · {secs}s</button>
        )}
        <button type="button" onClick={sample} className="text-[12px] underline">Use sample (Pidgin)</button>
        <label className="cursor-pointer text-[12px] underline">Upload audio
          <input type="file" accept="audio/*" className="hidden" onChange={(e) => e.target.files?.[0] && take(e.target.files[0])} />
        </label>
      </div>
      {audio && (
        <div className="mt-2 flex items-center gap-2">
          {url && <audio controls src={url} className="h-8 flex-1" />}
          <button type="button" onClick={transcribe} disabled={busy} className="btn-ink !py-1 whitespace-nowrap">{busy ? "Transcribing…" : "Transcribe & draft"}</button>
        </div>
      )}
      {error && <p className="mt-2 text-[12px] text-high">{error}</p>}
      {res && (
        <div className="mt-2 space-y-1.5 text-[12.5px]">
          <div><span className="text-mute">Heard ({res.draft.detected_language}):</span> <i>&ldquo;{res.transcript}&rdquo;</i></div>
          {res.draft.issues.length > 0 && <div><span className="text-mute">Issues:</span> {res.draft.issues.join(" · ")}</div>}
          {res.draft.uncertain.length > 0 && <div className="text-high">Unclear: {res.draft.uncertain.join("; ")}</div>}
          <div className={cx("rounded-[2px] bg-claim-soft px-2 py-1 text-[11.5px] text-claim")}>
            AI draft applied to the form below. Check every field before submitting. The recording is attached as evidence and its fingerprint is in the audit trail.
          </div>
        </div>
      )}
      {!audio && !res && <p className="mt-1.5 text-[11.5px] text-mute">Speak in Hausa, Yoruba, Igbo, Pidgin or English. Whisper transcribes it and the AI fills in the inspection form for you to check.</p>}
    </div>
  );
}
