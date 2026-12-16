"use client";

export const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type Session = {
  token: string;
  user: { id: string; name: string; email: string };
  org: { id: string; name: string; type: string };
  role: string;
  memberships: { org_id: string; org_name: string; role: string }[];
};

const KEY = "fieldproof.session";

export function getSession(): Session | null {
  if (typeof window === "undefined") return null;
  try {
    return JSON.parse(localStorage.getItem(KEY) || "null");
  } catch {
    return null;
  }
}
export function setSession(s: Session | null) {
  if (s) localStorage.setItem(KEY, JSON.stringify(s));
  else localStorage.removeItem(KEY);
}

export class ApiError extends Error {
  status: number;
  detail: any;
  constructor(status: number, message: string, detail?: any) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; form?: FormData } = {}): Promise<T> {
  const s = getSession();
  const headers: Record<string, string> = {};
  if (s) headers.Authorization = `Bearer ${s.token}`;
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  const res = await fetch(`${API}${path}`, { method: opts.method || (body ? "POST" : "GET"), headers, body });
  if (res.status === 401 && typeof window !== "undefined" && !path.startsWith("/api/auth")) {
    setSession(null);
    window.location.href = "/login";
  }
  if (!res.ok) {
    let msg = res.statusText;
    let detail: any;
    try {
      const j = await res.json();
      detail = j.detail;
      msg = typeof detail === "string" ? detail : detail?.message || JSON.stringify(detail);
    } catch {}
    throw new ApiError(res.status, msg, detail);
  }
  const ct = res.headers.get("content-type") || "";
  return (ct.includes("json") ? res.json() : res.blob()) as Promise<T>;
}

export async function blobUrl(path: string): Promise<string> {
  const b = await api<Blob>(path);
  return URL.createObjectURL(b);
}

export async function download(path: string, filename: string) {
  const url = await blobUrl(path);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

// ---------------------------------------------------------------- formatting

export const money = (v: number | null | undefined, cur = "NGN") =>
  v == null ? "—" : `${cur === "NGN" ? "₦" : cur + " "}${v.toLocaleString("en-NG", { maximumFractionDigits: 0 })}`;
export const moneyShort = (v: number | null | undefined, cur = "NGN") => {
  if (v == null) return "—";
  const sym = cur === "NGN" ? "₦" : cur + " ";
  if (Math.abs(v) >= 1e9) return `${sym}${(v / 1e9).toFixed(2)}bn`;
  if (Math.abs(v) >= 1e6) return `${sym}${(v / 1e6).toFixed(v % 1e6 === 0 ? 0 : 2)}m`;
  return money(v, cur);
};
export const pct = (v: number | null | undefined) => (v == null ? "—" : `${Math.round(v)}%`);
export const human = (s: string | null | undefined) => (s || "").replaceAll("_", " ");
export const dt = (s: string | null | undefined) =>
  s ? new Date(s).toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";
export const d = (s: string | null | undefined) =>
  s ? new Date(s).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }) : "—";

export const ROLE_LABEL: Record<string, string> = {
  org_admin: "Organisation Admin",
  portfolio_manager: "Portfolio Manager",
  project_manager: "Project Manager",
  field_officer: "Field Officer",
  verifier: "Independent Verifier",
  viewer: "Viewer",
};
