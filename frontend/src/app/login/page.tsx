"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import AuthFrame from "@/components/AuthFrame";
import { ErrorNote, Field } from "@/components/ui";
import { api, Session, setSession } from "@/lib/api";

const DEMO = [
  ["amaka@northbridge.demo", "Amaka Obi", "Portfolio Manager · Funder"],
  ["ibrahim@sahelbuild.demo", "Ibrahim Musa", "Project Manager · Contractor"],
  ["grace@sentinel.demo", "Grace Eze", "Field Officer · Monitor"],
  ["daniel@clearview.demo", "Daniel Adeyemi", "Independent Verifier"],
  ["admin@northbridge.demo", "Funder Admin", "Organisation Admin"],
];

export default function Login() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function go(e?: React.FormEvent, em = email, pw = password) {
    e?.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const s = await api<Session>("/api/auth/login", { body: { email: em, password: pw } });
      setSession(s);
      router.push("/dashboard");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthFrame>
      <div className="w-full max-w-[380px]">
        <h2 className="font-serif text-[26px] font-semibold">Sign in</h2>
        <p className="mt-1 text-mute">Access is scoped to your organisation and its projects.</p>
        <form onSubmit={go} className="mt-6 space-y-3">
          <Field label="Email"><input className="field" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></Field>
          <Field label="Password"><input className="field" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required /></Field>
          <ErrorNote error={error} />
          <button className="btn-ink w-full py-2" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>
        <p className="mt-4 text-[13px] text-mute">New organisation? <Link href="/register" className="text-ink underline">Register</Link></p>

        <div className="mt-8 border-t border-rule pt-5">
          <div className="kicker mb-2">Demo accounts · simulated data</div>
          <div className="space-y-1">
            {DEMO.map(([em, name, role]) => (
              <button key={em} onClick={() => go(undefined, em, "fieldproof-demo")}
                className="flex w-full items-center justify-between rounded-[3px] border border-transparent px-2.5 py-1.5 text-left hover:border-rule hover:bg-sheet">
                <span><span className="font-medium">{name}</span> <span className="text-mute">· {role}</span></span>
                <span className="text-mute">→</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </AuthFrame>
  );
}
