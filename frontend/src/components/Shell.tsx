"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";
import Tour, { startTour } from "./Tour";
import { api, getSession, ROLE_LABEL, Session, setSession } from "@/lib/api";
import { cx } from "./ui";

type Ctx = { session: Session; aiEnabled: boolean };
const SessionCtx = createContext<Ctx | null>(null);
export const useSession = () => useContext(SessionCtx)!;

const NAV = [
  { href: "/dashboard", label: "Portfolio", glyph: "▦" },
  { href: "/queue", label: "Verification queue", glyph: "◎" },
  { href: "/capture", label: "Field capture", glyph: "⌖" },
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
  const router = useRouter();
  const path = usePathname();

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

  return (
    <SessionCtx.Provider value={ctx}>
      <div className="flex min-h-screen">
        <aside className="sticky top-0 flex h-screen w-[228px] shrink-0 flex-col border-r border-rule bg-ink text-paper">
          <div className="px-5 pt-5 pb-6 text-paper"><Logo /></div>
          <nav className="flex-1 space-y-0.5 px-3">
            {NAV.map((n) => (
              <Link key={n.href} href={n.href}
                className={cx("flex items-center gap-3 rounded-[3px] px-3 py-2 text-[13.5px] transition",
                  path.startsWith(n.href) || (n.href === "/dashboard" && path.startsWith("/projects"))
                    ? "bg-paper/10 text-white" : "text-paper/65 hover:bg-paper/5 hover:text-paper")}>
                <span className="w-4 text-center text-[13px] opacity-80">{n.glyph}</span>{n.label}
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
          </div>
        </aside>
        <main className="grain min-w-0 flex-1">{children}</main>
      </div>
      <Tour />
    </SessionCtx.Provider>
  );
}
