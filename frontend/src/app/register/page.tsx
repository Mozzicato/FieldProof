"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import AuthFrame from "@/components/AuthFrame";
import { ErrorNote, Field } from "@/components/ui";
import { api, Session, setSession } from "@/lib/api";

export default function Register() {
  const router = useRouter();
  const [f, setF] = useState({ org_name: "", org_type: "funder", name: "", email: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const s = await api<Session>("/api/auth/register", { body: f });
      setSession(s);
      router.push("/dashboard");
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <AuthFrame>
      <form onSubmit={submit} className="w-full max-w-[400px] space-y-3">
        <h2 className="font-serif text-[26px] font-semibold">Register an organisation</h2>
        <p className="text-mute">You become its administrator and can invite colleagues with specific roles.</p>
        <Field label="Organisation name"><input className="field" value={f.org_name} onChange={set("org_name")} required /></Field>
        <Field label="Organisation type">
          <select className="field" value={f.org_type} onChange={set("org_type")}>
            <option value="funder">Development funder</option>
            <option value="monitor">Third-party monitoring organisation</option>
            <option value="assurance">Independent assurance firm</option>
            <option value="implementer">NGO / implementing partner</option>
            <option value="contractor">Contractor</option>
          </select>
        </Field>
        <Field label="Your name"><input className="field" value={f.name} onChange={set("name")} required /></Field>
        <Field label="Email"><input className="field" type="email" value={f.email} onChange={set("email")} required /></Field>
        <Field label="Password" hint="At least 8 characters"><input className="field" type="password" minLength={8} value={f.password} onChange={set("password")} required /></Field>
        <ErrorNote error={error} />
        <button className="btn-ink w-full py-2">Create organisation</button>
        <p className="text-[13px] text-mute">Already registered? <Link href="/login" className="text-ink underline">Sign in</Link></p>
      </form>
    </AuthFrame>
  );
}
