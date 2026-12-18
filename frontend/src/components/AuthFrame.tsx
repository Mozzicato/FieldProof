import { Logo } from "./Shell";

export default function AuthFrame({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden bg-ink p-12 text-paper lg:flex lg:flex-col">
        <Logo />
        <div className="mt-auto max-w-[520px]">
          <div className="kicker !text-paper/50">Project delivery assurance</div>
          <h1 className="mt-3 font-serif text-[44px] leading-[1.05] font-semibold">
            Prove what was promised.<br /><span className="text-claim">Verify</span> what was delivered.
          </h1>
          <p className="mt-5 text-[15px] leading-relaxed text-paper/70">
            One evidence layer from approved scope to payment, physical progress and post-completion use.
            AI finds inconsistencies; evidence supports findings; people make the decisions.
          </p>
          <div className="mt-10 grid grid-cols-3 gap-px overflow-hidden rounded-[3px] border border-paper/15 bg-paper/15 text-[12px]">
            {[["Contractor says", "80%", "text-claim"], ["Inspector saw", "35%", "text-sky-300"], ["Verified", "20%", "text-emerald-300"]].map(([l, v, c]) => (
              <div key={l} className="bg-ink px-4 py-3">
                <div className="text-paper/50 uppercase tracking-widest text-[10px]">{l}</div>
                <div className={`mt-1 font-serif text-[26px] font-semibold ${c}`}>{v}</div>
              </div>
            ))}
          </div>
          <p className="mt-3 text-[11px] text-paper/40">Demonstration scenario — simulated data.</p>
        </div>
        <svg className="pointer-events-none absolute -right-24 top-10 opacity-[.07]" width="520" height="520" viewBox="0 0 100 100">
          {Array.from({ length: 12 }).map((_, i) => <circle key={i} cx="50" cy="50" r={4 + i * 4} fill="none" stroke="white" strokeWidth=".3" />)}
          <path d="M50 0V100M0 50H100" stroke="white" strokeWidth=".3" />
        </svg>
      </div>
      <div className="flex items-center justify-center p-8">{children}</div>
    </div>
  );
}
