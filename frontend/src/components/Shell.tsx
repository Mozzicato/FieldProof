"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";
import Tour, { startTour } from "./Tour";
import { api, getSession, ROLE_LABEL, Session, setSession } from "@/lib/api";
import { clearOutbox } from "@/lib/outbox";
import { cx } from "./ui";

type Ctx = { session: Session; aiEnabled: boolean };
const SessionCtx = createContext<Ctx | null>(null);
export const useSession = () => useContext(SessionCtx)!;

const NAV = [
  { href: "/dashboard", label: "Portfolio", glyph: "▦" },
  { href: "/alerts", label: "Alerts", glyph: "◉" },
  { href: "/queue", label: "Verification queue", glyph: "◎" },
  { href: "/capture", label: "Field capture", glyph: "⌖" },
  { href: "/contractors", label: "Contractor records", glyph: "◇" },
  { href: "/organisation", label: "Organisation", glyph: "⚙" },
];

export function Logo({ small }: { small?: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <svg width={small ? 22 : 28} height={small ? 22 : 28} viewBox="0 0 32 32" aria-hidden>
        <rect x="1" y="1" width="30" height="30" rx="3" fill="none" stroke="currentColor" strokeWidth="2" />
        <path d="M8 22 L14 10 L18 18 L24 8" fill="none" stroke="#c2620a" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="24" cy="8" r="2.4" fill="#2f6b4f" />
      </svg>
      <span className={cx("font-serif font-semibold tracking-tight", small ? "text-[16px]" : "text-[20px]")}>FieldProof</span>
    </div>
  );
}

export default function Shell({ children }: { children: React.ReactNode }) {
  const [ctx, setCtx] = useState<Ctx | null>(null);
  const [online, setOnline] = useState(true);
  const [menu, setMenu] = useState(false);
  const [resetting, setResetting] = useState(false);
  const router = useRouter();
  const path = usePathname();

  useEffect(() => setMenu(false), [path]);

  // unread alerts: refreshed on navigation, every 30 s, and when the alerts page marks some read
  const [unread, setUnread] = useState(0);
  useEffect(() => {
    if (!getSession()) return;
    let live = true;
    const load = () => api("/api/alerts").then((a) => live && setUnread(a.unread)).catch(() => {});
    load();
    const t = setInterval(load, 30000);
    window.addEventListener("fieldproof:alerts", load);
    return () => { live = false; clearInterval(t); window.removeEventListener("fieldproof:alerts", load); };
  }, [path]);

  useEffect(() => {
    const s = getSession();
    if (!s) {
      router.replace("/login");
      return;
    }
    setCtx({ session: s, aiEnabled: false });
    api("/api/auth/me").then((me) => setCtx({ session: s, aiEnabled: !!me.ai_enabled })).catch(() => {});
    const on = () => setOnline(navigator.onLine);
    on();
    window.addEventListener("online", on);
    window.addEventListener("offline", on);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", on); };
  }, [router]);

  if (!ctx) return <div className="grid h-screen place-items-center text-mute">Loading…</div>;
  const s = ctx.session;

  async function resetDemo() {
    if (!confirm("Restore the demonstration data? Everything anyone has added to the demo is removed. Takes up to a minute.")) return;
    setResetting(true);
    try {
      await api("/api/demo/reset", { method: "POST" });
      await clearOutbox().catch(() => {});
      Object.keys(localStorage).filter((k) => k.startsWith("fieldproof.project")).forEach((k) => localStorage.removeItem(k));
      const fresh = await api<Session>("/api/auth/login", { body: { email: s.user.email, password: "fieldproof-demo" } });
      setSession(fresh);
      window.location.href = "/dashboard";
    } catch (e: any) {
      alert(e.message || "Reset failed");
      setResetting(false);
    }
  }

  const side = (
    <>
      <div className="px-5 pt-5 pb-6 text-paper"><Logo /></div>
      <nav className="flex-1 space-y-0.5 overflow-y-auto px-3">
        {NAV.map((n) => (
          <Link key={n.href} href={n.href}
            className={cx("flex items-center gap-3 rounded-[3px] px-3 py-2 text-[13.5px] transition",
              path.startsWith(n.href) || (n.href === "/dashboard" && path.startsWith("/projects"))
                ? "bg-paper/10 text-white" : "text-paper/65 hover:bg-paper/5 hover:text-paper")}>
            <span className="w-4 text-center text-[13px] opacity-80">{n.glyph}</span>{n.label}
            {n.href === "/alerts" && unread > 0 && <span className="ml-auto rounded-full bg-critical px-1.5 text-[11px] font-semibold text-white">{unread}</span>}
          </Link>
        ))}
      </nav>
      <div className="border-t border-paper/10 px-5 py-4 text-[12px]">
        <div className="flex items-center gap-2 text-paper/50">
          <span className={cx("h-1.5 w-1.5 rounded-full", online ? "bg-emerald-400" : "bg-amber-400")} />
          {online ? "Online" : "Offline — captures queued"}
          <span className="ml-auto">{ctx.aiEnabled ? "AI on" : "AI: rules mode"}</span>
        </div>
        <div className="mt-3 font-medium text-paper">{s.user.name}</div>
        <div className="text-paper/55">{ROLE_LABEL[s.role] || s.role}</div>
        <div className="text-paper/55">{s.org.name}</div>
        <button onClick={() => { startTour(); window.location.reload(); }}
          className="mt-3 mr-4 text-[12px] text-claim underline-offset-2 hover:underline">Guided tour</button>
        <button onClick={() => { setSession(null); router.replace("/login"); }}
          className="mt-3 text-[12px] text-paper/60 underline-offset-2 hover:text-paper hover:underline">Sign out</button>
        {s.user.email.endsWith(".demo") && (
          <button onClick={resetDemo} disabled={resetting}
            className="mt-2 block text-[11.5px] text-paper/45 underline-offset-2 hover:text-paper hover:underline">
            {resetting ? "Restoring demo data…" : "Reset demo data"}
          </button>
        )}
      </div>
    </>
  );

  return (
    <SessionCtx.Provider value={ctx}>
      <div className="flex min-h-screen flex-col md:flex-row">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-paper/10 bg-ink px-4 py-3 text-paper md:hidden">
          <Logo small />
          <Link href="/alerts" className="ml-auto mr-3 text-[13px] text-paper/80">Alerts{unread > 0 && <span className="ml-1 rounded-full bg-critical px-1.5 text-[11px] font-semibold text-white">{unread}</span>}</Link>
          <button onClick={() => setMenu(true)} aria-label="Open menu" className="rounded-[3px] border border-paper/20 px-2.5 py-1 text-[13px]">Menu</button>
        </header>
        {menu && (
          <div className="fixed inset-0 z-40 md:hidden" onClick={() => setMenu(false)}>
            <div className="absolute inset-0 bg-black/40" />
            <aside className="absolute left-0 top-0 flex h-full w-[260px] flex-col bg-ink text-paper shadow-xl" onClick={(e) => e.stopPropagation()}>
              {side}
            </aside>
          </div>
        )}
        <aside className="sticky top-0 hidden h-screen w-[228px] shrink-0 flex-col border-r border-rule bg-ink text-paper md:flex">{side}</aside>
        <main className="grain min-w-0 flex-1">{children}</main>
      </div>
      {resetting && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-ink/70 text-paper">
          <div className="rounded-[4px] bg-ink px-6 py-5 text-center shadow-xl">
            <div className="font-serif text-[20px]">Restoring the demonstration data…</div>
            <div className="mt-1 text-[13px] text-paper/60">Re-running the seeded scenario. This can take up to a minute.</div>
          </div>
        </div>
      )}
      <Tour />
    </SessionCtx.Provider>
  );
}
